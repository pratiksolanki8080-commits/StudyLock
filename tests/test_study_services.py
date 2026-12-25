import socket
import threading
import unittest
from unittest.mock import MagicMock, patch

from studylock.network import AllowlistProxy, _AllowlistProxyHandler, _ReusableThreadingTCPServer
from studylock.overlay import StudyOverlay
from studylock.phone_lock import PhoneLockServer


class StudyServiceTests(unittest.TestCase):
    def test_real_connect_requests_with_local_stub_upstream(self):
        proxy = AllowlistProxy(["gemini.google.com", "chatgpt.com"],
                               blocked_domains=["private.googleusercontent.com"],
                               blocked_keywords=["denied"])
        class Handler(_AllowlistProxyHandler):
            allowed = proxy.allowed
            blocked_domains = proxy.blocked_domains
            blocked_keywords = proxy.blocked_keywords

            def _tunnel(self, host, port):
                self.wfile.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")

        with _ReusableThreadingTCPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
            thread.start()
            try:
                for code, hosts in [
                    (200, ["gemini.google.com", "signaler-pa.clients6.google.com",
                           "content-push.googleapis.com", "lh3.googleusercontent.com",
                           "lh5.googleusercontent.com", "upload.google.com", "chatgpt.com",
                           "files.oaiusercontent.com", "cdn.oaistatic.com", "ws.chatgpt.com"]),
                    (403, ["private.googleusercontent.com", "denied.oaiusercontent.com",
                           "youtube.com", "www.google.com", "reddit.com",
                           "exampleoaiusercontent.com", "chatgpt.com.invalid"]),
                ]:
                    for host in hosts:
                        with self.subTest(host=host), socket.create_connection(server.server_address, 2) as sock:
                            sock.sendall(f"CONNECT {host}:443 HTTP/1.1\r\nHost: {host}\r\n\r\n".encode())
                            with sock.makefile("rb") as response:
                                self.assertEqual(int(response.readline().split()[1]), code)
            finally:
                server.shutdown()
                thread.join(2)

    def test_relay_drains_partial_response_when_upstream_closes(self):
        client, upstream = MagicMock(), MagicMock()
        upstream.recv.side_effect = [b"image-data", b""]
        client.send.side_effect = [2, 8]
        with patch("studylock.network.select.select", side_effect=[
            ([upstream], [], []), ([upstream], [client], []), ([], [client], [])
        ]):
            object.__new__(_AllowlistProxyHandler)._relay(client, upstream)
        self.assertEqual(client.send.call_count, 2)
        upstream.close.assert_called_once()

    def test_relay_finishes_upload_after_client_half_close(self):
        client, upstream = MagicMock(), MagicMock()
        client.recv.side_effect = [b"photo", b""]
        upstream.recv.side_effect = [b"ok", b""]
        upstream.send.side_effect = [3, 2]
        client.send.return_value = 2
        with patch("studylock.network.select.select", side_effect=[
            ([client], [], []), ([client], [upstream], []), ([], [upstream], []),
            ([upstream], [], []), ([upstream], [client], [])
        ]):
            object.__new__(_AllowlistProxyHandler)._relay(client, upstream)
        self.assertEqual(upstream.send.call_count, 2)
        upstream.shutdown.assert_called_once_with(socket.SHUT_WR)
        client.send.assert_called_once()

    def test_support_hosts_are_conditional_and_survive_break_end(self):
        for name in ("files.oaiusercontent.com", "lh3.googleusercontent.com", "signaler-pa.clients6.google.com"):
            handler = object.__new__(_AllowlistProxyHandler)
            handler.allowed = AllowlistProxy(["school.edu"]).allowed
            self.assertIsNotNone(handler._block_reason(name, name))
        proxy = AllowlistProxy(["chatgpt.com"])
        proxy.set_rest_music_access(True)
        proxy.set_rest_music_access(False)
        self.assertIn("oaiusercontent.com", proxy.allowed)
        self.assertNotIn("clients6.google.com", proxy.allowed)
        self.assertNotIn("spotify.com", proxy.allowed)

    def test_browser_cannot_conceal_stopped_apk_or_cancel_native_breach(self):
        with patch("studylock.phone_lock.get_lan_ip", return_value="127.0.0.1"):
            server = PhoneLockServer(block_name="study", mode="flowtime", start_unix=1, end_unix=3600)
        with patch("studylock.phone_lock.time.time", return_value=100):
            server._handle_native_heartbeat(True)
            server._handle_breach("Closed StudyLock phone tab", browser=True)
            self.assertTrue(server.check_status()["native_active"])
            self.assertFalse(server.check_status()["breached"])
        with patch("studylock.phone_lock.time.time", return_value=110):
            server._handle_heartbeat(True)
            self.assertTrue(server.check_status()["breached"])
            self.assertFalse(server.check_status()["connected"])
            server._handle_native_heartbeat(True)
            self.assertTrue(server.check_status()["connected"])
            server._handle_native_heartbeat(False)
            server._handle_heartbeat(True)
            self.assertFalse(server.check_status()["connected"])

    def test_pairing_yields_windows_once_and_preserves_app_rules(self):
        ui = object.__new__(StudyOverlay)
        ui.root = MagicMock()
        ui.root.state.return_value = "zoomed"
        ui._phone_qr_frame = frame = MagicMock()
        ui._phone_qr_status_lbl = MagicMock()
        ui._break_active = ui._urge_open = ui._in_pill_mode = False
        ui.allowed_apps = {ui._normalize(r'"C:\Program Files\Example\Code.EXE"')}
        ui.blocked_apps = set()
        ui._native_paired_once = False
        ui.phone_lock = MagicMock()
        ui.phone_lock.check_status.return_value = dict(native_active=True, paired=True,
            connected=True, breached=False, breach_count=0)
        ui._was_phone_paired = ui._was_timer_frozen = ui.require_phone_lock = False
        ui._tick_n = 1
        ui.on_timer_sync = ui.phone_btn = ui._pill_phone_lbl = None
        ui.phone_alert_lbl = MagicMock()
        for _ in range(2):
            self.assertFalse(ui._sync_phone_state(1))
        frame.destroy.assert_called_once()
        ui.root.iconify.assert_called_once()
        ui.root.focus_force.assert_not_called()
        self.assertTrue(ui._is_allowed_proc("code.exe"))
        self.assertFalse(ui._is_allowed_proc("code-other.exe"))
