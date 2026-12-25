import importlib.util
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import MagicMock, patch

from studylock import instance
from studylock.phone_lock import PhoneLockServer

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("resume_preview", ROOT / "studylock.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class ResumePreviewTests(unittest.TestCase):
    def test_secondary_launch_never_reapplies_network_or_reads_session(self):
        with patch.object(instance, "claim", return_value=False), patch.object(app, "load_session") as load:
            app.main()
            load.assert_not_called()

    def test_existing_window_receives_show_request(self):
        root, kernel, restore = MagicMock(), MagicMock(), MagicMock()
        kernel.WaitForSingleObject.side_effect = [0, 258]
        with patch.object(instance, "_kernel", kernel), patch.object(instance, "_event", 7):
            instance.listen(root, restore)
            for _ in range(2):
                root.after.call_args.args[1]()
            restore.assert_called_once()

    def test_recovery_is_explicit_and_needs_no_phone(self):
        for recover in (True, False):
            session = dict(end_unix=time.time()+600, require_phone_lock=True)
            with patch.object(instance, "claim", return_value=True), patch.object(app, "load_session", return_value=session), \
                 patch.object(app.messagebox, "askyesno", return_value=recover), \
                 patch.object(app, "unlock_cleanup") as cleanup, patch.object(app, "start_lock_session") as start:
                app.main()
                if recover:
                    cleanup.assert_called_once_with(held=False, parking_lot=[])
                    start.assert_not_called()
                else:
                    start.assert_called_once_with(session)
                    cleanup.assert_not_called()

    def test_refresh_qr_keeps_current_token_and_updates_dhcp(self):
        with patch("studylock.phone_lock.get_lan_ip", side_effect=["127.0.0.1", "192.168.1.9", "127.0.0.1"]):
            server = PhoneLockServer(block_name="test", mode="flowtime", start_unix=1, end_unix=2)
            token = server.token
            server.refresh_pairing_address()
            server.refresh_pairing_address()
            self.assertEqual(server.url, f"http://192.168.1.9:{server.port}/?t={token}")

    def test_admin_receiver_has_no_device_control_policies(self):
        base = ROOT / "android/app/src/main"
        key = "{http://schemas.android.com/apk/res/android}"
        app_manifest = ET.parse(base / "AndroidManifest.xml")
        receiver = next(item for item in app_manifest.findall("./application/receiver")
                        if item.get(key + "name") == ".SessionAdmin")
        self.assertEqual(receiver.get(key+"permission"), "android.permission.BIND_DEVICE_ADMIN")
        self.assertEqual(receiver.find("meta-data").get(key+"resource"), "@xml/session_admin")
        policy = ET.parse(base / "res/xml/session_admin.xml")
        self.assertEqual(list(policy.find("uses-policies")), [])

    def test_paused_session_past_original_deadline_still_offers_recovery(self):
        session = dict(end_unix=120, phone_timer_paused=True, phone_timer_saved_at=100)
        with patch.object(instance, "claim", return_value=True), patch.object(app.time, "time", return_value=900), \
             patch.object(app, "load_session", return_value=session), patch.object(app, "unlock_cleanup") as cleanup, \
             patch.object(app.messagebox, "askyesno", return_value=False) as prompt, patch.object(app, "start_lock_session") as start:
            app.main()
            prompt.assert_called_once()
            start.assert_called_once_with(session)
            self.assertEqual(session["end_unix"], 120)
            self.assertTrue(session["phone_timer_paused"])
            cleanup.assert_not_called()

    def test_damaged_state_never_starts_or_overwrites_a_session(self):
        for saved in (None, {"end_unix": "nan"}, {"end_unix": "inf"}):
            with patch.object(instance, "claim", return_value=True), patch.object(app, "load_session", return_value=saved), \
                 patch.object(app, "STATE_FILE") as path, patch.object(app.messagebox, "showerror") as error, \
                 patch.object(app, "unlock_cleanup") as cleanup, patch.object(app, "start_lock_session") as start:
                path.exists.return_value = True
                app.main()
                error.assert_called_once()
                cleanup.assert_not_called()
                start.assert_not_called()
