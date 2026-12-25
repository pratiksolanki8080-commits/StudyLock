"""Disposable CI emulator only. Test the actual APK against a loopback PC fixture."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import subprocess
import threading
import time
from urllib.parse import quote
import xml.etree.ElementTree as ET

PACKAGE = "com.studylock.companion"


class Desktop(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/state?t=stale":
            self.send_error(403)
        elif self.path == "/api/state?t=fresh":
            now = time.time()
            data = json.dumps(dict(ok=True, ended=False, mode="countdown",
                                   now_unix=now, end_unix=now+900)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)


def adb(*args):
    return subprocess.check_output(["adb", "-s", "emulator-5554", *args], timeout=25, text=True).strip()


def find(text, tap=False):
    for _ in range(5):
        time.sleep(0.6)
        adb("shell", "uiautomator", "dump", "/sdcard/screen.xml")
        root = ET.fromstring(adb("exec-out", "cat", "/sdcard/screen.xml"))
        for node in root.iter("node"):
            if text.lower() in node.get("text", "").lower():
                if tap:
                    assert node.get("enabled") == "true"
                    x, y, right, bottom = map(int, re.findall(r"\d+", node.get("bounds")))
                    adb("shell", "input", "tap", str((x+right)//2), str((y+bottom)//2))
                return node
    print([n.get("text", "")[:50] for n in root.iter("node") if n.get("text")])
    raise AssertionError(text)


def open_link(key):
    url = quote("http://127.0.0.1:17891/?t=" + key, safe="")
    adb("shell", "am", "start", "-W", "-a", "android.intent.action.VIEW",
        "-d", "studylock://pair?url=" + url, PACKAGE)
    find("Choose apps or pin screen", tap=True)


def main():
    if os.getenv("GITHUB_ACTIONS") != "true" or adb("shell", "getprop", "ro.kernel.qemu") != "1":
        raise RuntimeError("Requires a disposable Actions emulator")
    adb("install", "StudyLock-Android.apk")
    adb("shell", "appops", "set", PACKAGE, "GET_USAGE_STATS", "allow")
    adb("reverse", "tcp:17891", "tcp:17891")
    with ThreadingHTTPServer(("127.0.0.1", 17891), Desktop) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            open_link("stale")
            find("Session expired")
            find("OK", tap=True)
            open_link("fresh")
            switch = find("Uninstall guard")
            assert switch.get("checked") == "false" and switch.get("enabled") == "true"
            find("Cancel", tap=True)
        finally:
            server.shutdown()
    open_link("offline")
    find("PC unreachable")
    find("Go back", tap=True)
    print("Stale URL, fresh URL, opt-in guard and offline cancellation passed")


if __name__ == "__main__":
    main()
