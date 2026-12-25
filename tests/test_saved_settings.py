from pathlib import Path
import socket
import tempfile
import threading
import unittest
from unittest.mock import MagicMock, patch

from studylock import passwords, pro_ui
from studylock.overlay import hash_pw
from studylock.network import AllowlistProxy, _AllowlistProxyHandler, _ReusableThreadingTCPServer


class SettingsTests(unittest.TestCase):
    def test_locked_verifier_and_lists_survive_restart(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(pro_ui, "_settings_path", return_value=Path(temp)/"prefs"):
            ui = object.__new__(pro_ui.StudyLockDesktopApp)
            ui.demo_mode = False
            ui.root = ui.password_btn = MagicMock()
            ui.audio_preset = "none"
            ui._vars = ui._entries = {}
            ui._boxes = {}
            for name, value in [("allowed_sites", "gemini.google.com"), ("allowed_apps", "brave.exe")]:
                ui._boxes[name] = MagicMock()
                ui._boxes[name].get.return_value = value
            ui.exit_record = None
            with patch.object(pro_ui.simpledialog, "askstring", side_effect=["secret-a", "secret-a"]):
                ui._manage_password()
            saved = pro_ui._read_preferences()
            self.assertNotIn("secret-a", str(saved))
            self.assertEqual(saved["allowed_sites"], "gemini.google.com")
            self.assertEqual(saved["allowed_apps"], "brave.exe")
            self.assertTrue(passwords.matches("secret-a", saved["exit_record"]))
            with patch.object(pro_ui.simpledialog, "askstring", return_value="wrong"), patch.object(pro_ui.messagebox, "showerror"):
                ui._manage_password()
            self.assertEqual(pro_ui._read_preferences(), saved)
            with patch.object(pro_ui.simpledialog, "askstring", side_effect=["secret-a", "secret-b", "secret-b"]):
                ui._manage_password()
            new = pro_ui._read_preferences()["exit_record"]
            self.assertFalse(passwords.matches("secret-a", new))
            self.assertTrue(passwords.matches("secret-b", new))
            self.assertTrue(passwords.matches("legacy", hash_pw("legacy")))

    def test_brave_shortcut_and_video_hosts_are_opt_in(self):
        ui = object.__new__(pro_ui.StudyLockDesktopApp)
        ui.root = MagicMock()
        ui.quick_site, ui.quick_browser, ui.undo_rules = MagicMock(), MagicMock(), MagicMock()
        ui.quick_site.get.return_value = "YouTube"
        ui.quick_browser.get.return_value = "Brave"
        ui._vars = {"network_off": MagicMock()}
        ui._boxes = {k: MagicMock() for k in ("allowed_apps", "allowed_sites", "custom_blocked_domains", "blocked_apps", "blocked_keywords")}
        for box in ui._boxes.values():
            box.get.return_value = ""
        ui._boxes["custom_blocked_domains"].get.return_value = "youtube.com\nreddit.com"
        with patch.object(pro_ui.messagebox, "askokcancel", return_value=True):
            ui._quick_add()
        ui._boxes["custom_blocked_domains"].insert.assert_called_once_with("1.0", "reddit.com")
        self.assertIn("brave.exe", ui._boxes["allowed_apps"].insert.call_args.args[1])
        for host in ("googlevideo.com", "ytimg.com"):
            self.assertIn(host, AllowlistProxy(["youtube.com"]).allowed)
            self.assertNotIn(host, AllowlistProxy(["gemini.google.com"]).allowed)

    def test_prompt_sent_with_headers_and_streamed_response(self):
        with socket.socket() as origin:
            origin.bind(("127.0.0.1", 0))
            origin.listen()
            origin.settimeout(4)
            class Handler(_AllowlistProxyHandler):
                allowed = AllowlistProxy(["gemini.google.com"]).allowed

                def _tunnel(self, host, port):
                    super()._tunnel("127.0.0.1", origin.getsockname()[1])

            with _ReusableThreadingTCPServer(("127.0.0.1", 0), Handler) as server:
                threading.Thread(target=server.handle_request, daemon=True).start()
                with socket.create_connection(server.server_address, 4) as client:
                    client.sendall(b"CONNECT gemini.google.com:443 HTTP/1.1\r\n\r\nprompt")
                    with origin.accept()[0] as peer, client.makefile("rb") as stream:
                        peer.settimeout(4)
                        self.assertIn(b"200", stream.readline())
                        self.assertEqual(stream.readline(), b"\r\n")
                        self.assertEqual(peer.makefile("rb").read(6), b"prompt")
                        for piece in (b"start", b"reply" * 60000, b"done"):
                            peer.sendall(piece)
                            self.assertEqual(stream.read(len(piece)), piece)
