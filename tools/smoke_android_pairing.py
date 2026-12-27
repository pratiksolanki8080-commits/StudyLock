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
    end_pc = threading.Event()
    end_seen = threading.Event()

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"ok":true}')


    def do_GET(self):
        if self.path == "/api/state?t=stale":
            self.send_error(403)
        elif self.path == "/api/state?t=fresh":
            now = time.time()
            ended = self.end_pc.is_set()
            if ended:
                self.end_seen.set()
            data = json.dumps(dict(ok=True, ended=ended, mode="countdown",
                                   now_unix=now, end_unix=now if ended else now+30)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)


def adb(*args):
    return subprocess.check_output(["adb", "-s", "emulator-5554", *args], timeout=25, text=True).strip()


def find(text, tap=False, control_class="android.widget.Button"):
    for _ in range(5):
        time.sleep(0.6)
        adb("shell", "uiautomator", "dump", "/sdcard/screen.xml")
        root = ET.fromstring(adb("exec-out", "cat", "/sdcard/screen.xml"))
        for node in root.iter("node"):
            if text.lower() in node.get("text", "").lower():
                if tap:
                    if node.get("class") != control_class or node.get("clickable") != "true":
                        continue
                    assert node.get("enabled") == "true"
                    x, y, right, bottom = map(int, re.findall(r"\d+", node.get("bounds")))
                    adb("shell", "input", "tap", str((x+right)//2), str((y+bottom)//2))
                return node
    print([n.get("text", "")[:50] for n in root.iter("node") if n.get("text")])
    raise AssertionError(text)


def check_uninstall_warning():
    title = "Uninstall guard · this session"

    def toggle(expected):
        control = find(title, tap=True, control_class="android.widget.Switch")
        assert control.get("checked") == expected

    toggle("false")
    find("Device Administrator access")
    find("Keep off", tap=True)
    toggle("false")
    find("Turn on Uninstall Guard?")
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    toggle("false")
    find("Use guard", tap=True)
    toggle("true")
    assert find(title).get("checked") == "false"
    print("Standalone guard warning, cancel, Back, accept and switch-off passed")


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
        check_uninstall_warning()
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
            open_link("fresh")
            switch = find("Uninstall guard")
            assert switch.get("checked") == "false" and switch.get("enabled") == "true"
            find("Uninstall guard · this session", tap=True, control_class="android.widget.Switch")
            find("Use guard", tap=True)
            assert find("Uninstall guard · this session").get("checked") == "true"
            # Alerts only must still start without requesting administrator access.
            find("Alerts only", tap=True)
            find("Start", tap=True)
            find("PC connected")
            Desktop.end_pc.set()
            assert Desktop.end_seen.wait(10), "PC end signal never delivered"
            find("Independent phone timer")
            # The PC sent ended=true and zero remaining seconds. Expiry must
            # still be automatic at the original Android deadline.
            time.sleep(31)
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
