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


TOKEN = "0123456789abcdef" * 2
SESSION_SECONDS = 60


class Desktop(BaseHTTPRequestHandler):
    end_pc = threading.Event()
    end_seen = threading.Event()
    offline = threading.Event()
    heartbeats = 0

    def state(self):
        now = time.time()
        ended = self.end_pc.is_set()
        if ended:
            self.end_seen.set()
        data = json.dumps(dict(ok=True, ended=ended, mode="countdown",
                               now_unix=now, end_unix=now if ended else now+SESSION_SECONDS)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if self.offline.is_set():
            self.send_error(503)
        elif self.path == "/api/native_heartbeat?t=" + TOKEN:
            Desktop.heartbeats += 1
            self.state()
        elif self.path.endswith("?t=" + TOKEN):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
        else:
            self.send_error(403)

    def do_GET(self):
        if self.offline.is_set():
            self.send_error(503)
        elif self.path == "/api/state?t=stale":
            self.send_error(403)
        elif self.path == "/api/state?t=" + TOKEN:
            self.state()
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
                    if node.get("class") != "android.widget.Button" or node.get("clickable") != "true":
                        continue
                    assert node.get("enabled") == "true"
                    x, y, right, bottom = map(int, re.findall(r"\d+", node.get("bounds")))
                    adb("shell", "input", "tap", str((x+right)//2), str((y+bottom)//2))
                return node
    print([n.get("text", "")[:50] for n in root.iter("node") if n.get("text")])
    raise AssertionError(text)


def remaining(node):
    match = re.search(r"(\d{2}):(\d{2}):(\d{2})", node.get("text", ""))
    assert match, node.attrib
    h, m, sec = map(int, match.groups())
    return h * 3600 + m * 60 + sec


def open_link(key):
    url = quote("http://127.0.0.1:17891/?t=" + key, safe="")
    adb("shell", "am", "start", "-W", "-a", "android.intent.action.VIEW",
        "-d", "studylock://pair?url=" + url, PACKAGE)
    find("Choose apps or pin screen", tap=True)


def main():
    if os.getenv("GITHUB_ACTIONS") != "true" or adb("shell", "getprop", "ro.kernel.qemu") != "1":
        raise RuntimeError("Requires a disposable Actions emulator")
    adb("install", "StudyLock-Android.apk")
    adb("shell", "svc", "wifi", "disable")
    adb("shell", "svc", "data", "disable")
    try:
        adb("shell", "am", "start", "-W", "-n", PACKAGE + "/.MainActivity")
        find("Start without PC", tap=True)
        find("Phone timer")
        find("Voice reminders")
        find("Alerts only", tap=True)
        find("Start", tap=True)
        find("Independent phone timer")
        find("Park a thought on this phone", tap=True)
        find("Parking Lot · this phone")
        find("Cancel", tap=True)
        find("End phone monitoring", tap=True)
        find("End monitoring", tap=True)
        find("Start without PC")
    finally:
        adb("shell", "svc", "wifi", "enable")
        adb("shell", "svc", "data", "enable")
    print("Fresh standalone launch and local notes without pairing or Usage Access passed")
    adb("shell", "appops", "set", PACKAGE, "GET_USAGE_STATS", "allow")
    adb("reverse", "tcp:17891", "tcp:17891")
    with ThreadingHTTPServer(("127.0.0.1", 17891), Desktop) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            open_link("stale")
            find("Session expired")
            find("OK", tap=True)
            open_link(TOKEN)
            switch = find("Uninstall guard")
            assert switch.get("checked") == "false" and switch.get("enabled") == "true"
            find("Alerts only", tap=True)
            started = time.monotonic()
            find("Start", tap=True)
            before = remaining(find("PC connected"))
            first_count = Desktop.heartbeats
            assert first_count > 0
            # Simulate a laptop down for longer than the online-contact window.
            Desktop.offline.set()
            time.sleep(10)
            offline = remaining(find("PC offline"))
            assert 0 < offline < before, (before, offline)
            Desktop.offline.clear()
            after = remaining(find("PC connected"))
            assert 0 < after < offline, (offline, after)
            assert Desktop.heartbeats > first_count
            print("Phone reconnected without QR or browser; its countdown kept running")
            Desktop.end_pc.set()
            assert Desktop.end_seen.wait(10), "PC end signal never delivered"
            detached = remaining(find("Independent phone timer"))
            assert 0 < detached <= after
            # The PC sent ended=true and zero remaining seconds. Expiry must
            # still be automatic at the original Android deadline.
            time.sleep(max(0, SESSION_SECONDS + 4 - (time.monotonic() - started)))
            find("Start without PC")
            print("PC end ignored, local expiry and phone-only session passed")
        finally:
            server.shutdown()
    adb("shell", "appops", "set", PACKAGE, "GET_USAGE_STATS", "allow")
    open_link("offline")
    find("PC unreachable")
    find("Go back", tap=True)
    print("Stale URL, fresh URL, opt-in guard and offline cancellation passed")


if __name__ == "__main__":
    main()
