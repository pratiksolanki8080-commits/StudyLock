"""Power-loss regressions; all listeners are loopback in tests."""
import ctypes
import json
import socket
import socketserver
import time
import unittest
from http.client import HTTPConnection
from unittest.mock import MagicMock, patch

from studylock.phone_lock import PhoneLockServer, _ReusableHTTPServer, _discovery_mac, discovery_reply
from studylock.overlay import _is_windows_system_dialog, StudyOverlay
from studylock.session import ensure_phone_pairing_token

TOKEN = "0123456789abcdef" * 2
NONCE = "00112233445566778899aabbccddeeff"


def heartbeat(port, token):
    conn = HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        conn.request("POST", "/api/native_heartbeat?t=" + token,
                     body='{"visible":true}', headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


def stop_as_if_power_lost(server):
    if server._discovery:
        server._discovery.shutdown()
        server._discovery.server_close()
    server._server.shutdown()
    server._server.server_close()


class ReconnectTests(unittest.TestCase):
    def test_saved_session_keeps_token_across_restart_and_rotates_new_session(self):
        session = {}
        token = ensure_phone_pairing_token(session)
        reloaded = json.loads(json.dumps(session))
        self.assertEqual(ensure_phone_pairing_token(reloaded), token)
        self.assertNotEqual(ensure_phone_pairing_token({}), token)
        self.assertNotEqual(ensure_phone_pairing_token({"phone_pairing_token": "not a token"}), "not a token")

    def test_original_apk_can_resume_same_session_but_not_a_new_session(self):
        # Exercise HTTP instead of mocking a heartbeat. The phone still knows
        # its original QR after abrupt loss of the Windows process.
        token = ensure_phone_pairing_token({})
        udp_server = socketserver.UDPServer
        with patch("studylock.phone_lock.get_lan_ip", return_value="127.0.0.1"), \
             patch("studylock.phone_lock.add_firewall_rule", return_value=False), \
             patch("studylock.phone_lock._ReusableHTTPServer", side_effect=lambda addr, handler: _ReusableHTTPServer(("127.0.0.1", addr[1]), handler)), \
             patch("studylock.phone_lock.socketserver.UDPServer", side_effect=lambda addr, handler: udp_server(("127.0.0.1", addr[1]), handler)):
            def server(secret, port):
                return PhoneLockServer(block_name="test", mode="countdown",
                    start_unix=time.time(), end_unix=time.time()+600, port=port, token=secret)
            first = server(token, 0)
            self.assertTrue(first.start()[0])
            port = first._server.server_port
            try:
                self.assertEqual(heartbeat(port, token)[0], 200)
            finally:
                stop_as_if_power_lost(first)
            resumed = server(token, port)
            self.assertTrue(resumed.start()[0])
            try:
                self.assertFalse(resumed.check_status()["paired"])
                self.assertEqual(heartbeat(port, token)[0], 200)
                self.assertTrue(resumed.check_status()["native_active"])
                self.assertNotIn(token, json.dumps(resumed.snapshot_payload()))
                request = f"SL1 {NONCE} {_discovery_mac(token, 'find', NONCE)}".encode()
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
                    client.settimeout(2)
                    client.sendto(request, ("127.0.0.1", port))
                    reply, addr = client.recvfrom(256)
                    self.assertEqual(addr, ("127.0.0.1", port))
                    self.assertEqual(reply, discovery_reply(token, request))
            finally:
                stop_as_if_power_lost(resumed)
            fresh = server(None, port)
            self.assertTrue(fresh.start()[0])
            try:
                self.assertEqual(heartbeat(port, token)[0], 403)
                self.assertFalse(fresh.check_status()["paired"])
            finally:
                stop_as_if_power_lost(fresh)

    def test_discovery_is_authenticated_and_uses_shared_android_vectors(self):
        proof = "bcec9521f587864f930eceadef4e45f5950682ebb1c0535ce2b3ff9142d6310c"
        expected = "c72d961a0d0b538659d43f2bf5bc64a1919098bd630212465a705e6f12eb55c7"
        request = f"SL1 {NONCE} {proof}".encode()
        self.assertEqual(discovery_reply(TOKEN, request), f"SL1 {NONCE} {expected}".encode())
        self.assertIsNone(discovery_reply("a"*32, request))
        self.assertIsNone(discovery_reply(TOKEN, request[:-1] + b"0" if request[-1:] != b"0" else request[:-1]+b"1"))
        self.assertIsNone(discovery_reply(TOKEN, b"hello"))
        self.assertNotIn(TOKEN.encode(), request)


class BatteryDialogTests(unittest.TestCase):
    def test_native_system_modal_is_exempt_not_a_browser_dialog(self):
        user32 = MagicMock()
        def set_class(hwnd, buf, length):
            buf.value = "#32770"
        user32.GetClassNameW.side_effect = set_class
        with patch.object(ctypes, "windll", MagicMock(user32=user32), create=True):
            self.assertTrue(_is_windows_system_dialog(1, r"C:\Windows\System32\battery.exe"))
            self.assertFalse(_is_windows_system_dialog(1, r"C:\Users\Me\chrome.exe"))
            self.assertFalse(_is_windows_system_dialog(1, r"C:\Windows\System32-fake\chrome.exe"))

    def test_essential_system_window_is_never_minimized_by_keyword(self):
        overlay = object.__new__(StudyOverlay)
        overlay._stop_evt = MagicMock()
        overlay._stop_evt.wait.side_effect = [False, True]
        overlay._finished = False
        overlay._own_pid = 99
        overlay.blocked_apps = []
        overlay.blocked_keywords = ["battery"]
        overlay.allowed_apps = ["notepad.exe"]
        with patch("studylock.overlay.HAS_PSUTIL", True), \
             patch("studylock.overlay.psutil", create=True) as processes, \
             patch("studylock.overlay._get_foreground_info", return_value=(1, 2, "Low battery")), \
             patch("studylock.overlay._minimize_hwnd") as minimize:
            processes.Process.return_value.name.return_value = "ShellExperienceHost.exe"
            overlay._watch_loop()
            minimize.assert_not_called()
