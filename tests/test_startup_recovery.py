import time
import unittest
from unittest.mock import patch

import studylock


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

        with patch.object(studylock, "StudyOverlay", side_effect=RuntimeError("UI failed")):
            with patch.object(studylock, "unlock_cleanup") as cleanup:
                with patch.object(studylock.messagebox, "showerror") as show_error:
                    studylock.start_lock_session(session, network_preapplied=True)

        cleanup.assert_called_once_with(held=False, parking_lot=[])
        show_error.assert_called_once()
        self.assertIn("UI failed", show_error.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
