import importlib.util
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

_spec = importlib.util.spec_from_file_location(
    "studylock_app_under_test", Path(__file__).resolve().parents[1] / "studylock.py"
)
assert _spec is not None and _spec.loader is not None
studylock_app = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = studylock_app
_spec.loader.exec_module(studylock_app)


class StartupRecoveryTests(unittest.TestCase):
    def test_focus_window_constructor_crash_runs_network_cleanup(self) -> None:
        now = time.time()
        session = {
            "mode": "countdown",
            "start_unix": now,
            "end_unix": now + 3600,
            "pause_music": False,
            "use_proxy": False,
            "use_family_dns": False,
            "enable_phone_lock": False,
            "enable_adb_block": False,
            "allowed_apps": [],
            "blocked_apps": [],
            "allowed_sites": [],
            "blocked_domains": [],
            "custom_blocked_domains": [],
            "blocked_keywords": [],
            "extra_hosts_lines": [],
            "parking_lot": [],
        }

        with patch.object(studylock_app, "StudyOverlay", side_effect=RuntimeError("UI failed")):
            with patch.object(studylock_app, "unlock_cleanup") as cleanup:
                with patch.object(studylock_app.messagebox, "showerror") as show_error:
                    studylock_app.start_lock_session(session, network_preapplied=True)

        cleanup.assert_called_once_with(held=False, parking_lot=[])
        show_error.assert_called_once()
        self.assertIn("UI failed", show_error.call_args.args[1])


    def test_failed_session_write_prevents_network_edits(self):
        with patch.object(studylock_app, "save_session", side_effect=OSError), \
             patch.object(studylock_app, "apply_hosts_block") as hosts, \
             patch.object(studylock_app, "apply_family_dns") as dns, \
             patch.object(studylock_app.messagebox, "showerror"):
            self.assertFalse(studylock_app.prepare_session({"blocked_domains": ["example.org"]}))
        hosts.assert_not_called()
        dns.assert_not_called()

    def test_failure_after_network_edit_rolls_back(self):
        with patch.object(studylock_app, "save_session"), \
             patch.object(studylock_app, "install_startup"), \
             patch.object(studylock_app, "apply_hosts_block", return_value=(True, "")), \
             patch.object(studylock_app, "apply_family_dns", side_effect=RuntimeError), \
             patch.object(studylock_app, "unlock_cleanup") as cleanup, \
             patch.object(studylock_app.messagebox, "showerror"):
            self.assertFalse(studylock_app.prepare_session({"blocked_domains": ["example.org"]}))
        cleanup.assert_called_once_with(held=False)


    def test_orphan_network_journal_is_recovered_on_logon(self):
        from studylock import instance
        with patch.object(instance, "claim", return_value=True), \
             patch.object(studylock_app.sys, "argv", ["StudyLock.exe", "--resume"]), \
             patch.object(studylock_app, "load_session", return_value=None), \
             patch.object(studylock_app, "STATE_FILE") as state, \
             patch.object(studylock_app, "DNS_BACKUP") as dns, \
             patch.object(studylock_app, "unlock_cleanup") as cleanup:
            state.exists.return_value = False
            dns.exists.return_value = True
            studylock_app.main()
        cleanup.assert_called_once_with(held=False)

    def test_logon_recovery_installed_before_persistent_network_edits(self):
        calls = []
        with patch.object(studylock_app, "save_session", side_effect=lambda s: calls.append("save")), \
             patch.object(studylock_app, "install_startup", side_effect=lambda: calls.append("startup")), \
             patch.object(studylock_app, "apply_family_dns", side_effect=lambda: (calls.append("dns") or True, "")):
            self.assertTrue(studylock_app.prepare_session({}))
        self.assertEqual(calls, ["save", "startup", "dns"])


if __name__ == "__main__":
    unittest.main()
