import unittest
from unittest.mock import patch

from studylock.process_utils import hidden_subprocess_kwargs
from studylock.session import _startup_vbs


class ProcessUtilityTests(unittest.TestCase):
    def test_non_windows_subprocess_options_are_empty(self) -> None:
        with patch("studylock.process_utils.os.name", "posix"):
            self.assertEqual(hidden_subprocess_kwargs(), {})

    def test_startup_vbs_runs_the_resume_command_hidden(self) -> None:
        script = _startup_vbs('"C:\\StudyLock\\StudyLock.exe" --resume')
        self.assertIn('WshShell.Run', script)
        self.assertIn('""C:\\StudyLock\\StudyLock.exe"" --resume', script)
        self.assertIn(', 0, False', script)
        self.assertNotIn("cmd.exe", script.lower())
        self.assertNotIn(".bat", script.lower())


if __name__ == "__main__":
    unittest.main()
