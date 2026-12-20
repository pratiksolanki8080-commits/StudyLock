import unittest
from types import SimpleNamespace
from unittest.mock import patch, MagicMock

from studylock.sounds import (
    launch_spotify,
    pause_spotify_media,
    spotify_pause_powershell_command,
)


class SpotifyPauseTests(unittest.TestCase):
    def test_powershell_targets_spotify_only_and_waits_for_pause(self) -> None:
        command = spotify_pause_powershell_command()
        self.assertIn("SourceAppUserModelId", command)
        self.assertIn("(?i)spotify", command)
        self.assertIn("PlaybackStatus.ToString() -eq 'Playing'", command)
        self.assertIn("TryPauseAsync()", command)
        self.assertIn("MakeGenericMethod([bool])", command)
        self.assertIn("GetAwaiter().GetResult()", command)
        self.assertNotIn("SendKeys", command)

    @patch("studylock.sounds.subprocess.run")
    def test_pause_spotify_returns_true_only_when_spotify_confirms(self, run) -> None:
        run.return_value = MagicMock(stdout="PAUSED_SPOTIFY", returncode=0)
        self.assertTrue(pause_spotify_media())
        run.assert_called_once()
        self.assertEqual(run.call_args.kwargs["timeout"], 6.0)

    @patch("studylock.sounds.subprocess.run")
    def test_pause_spotify_returns_false_when_no_native_session_is_found(self, run) -> None:
        run.return_value = MagicMock(stdout="", returncode=0)
        self.assertFalse(pause_spotify_media())

    @patch("studylock.sounds.subprocess.run")
    def test_pause_spotify_accepts_already_stopped_or_missing_session(self, run) -> None:
        run.return_value = MagicMock(stdout="SPOTIFY_ALREADY_STOPPED", returncode=0)
        self.assertTrue(pause_spotify_media())
        run.return_value = MagicMock(stdout="SPOTIFY_SESSION_NOT_FOUND", returncode=0)
        self.assertTrue(pause_spotify_media())

    @patch("studylock.sounds.subprocess.run", side_effect=TimeoutError("timeout"))
    def test_pause_spotify_handles_media_command_timeout(self, _run) -> None:
        self.assertFalse(pause_spotify_media())

    def test_spotify_desktop_launch_uses_windows_shell_execute(self) -> None:
        shell = SimpleNamespace(ShellExecuteW=MagicMock(return_value=42))
        with patch("studylock.sounds.os.name", "nt"):
            with patch("studylock.sounds.ctypes.windll", SimpleNamespace(shell32=shell), create=True):
                with patch("studylock.sounds.webbrowser.open") as open_web:
                    self.assertEqual(launch_spotify(), "desktop")
        shell.ShellExecuteW.assert_called_once()
        open_web.assert_not_called()

    def test_spotify_uses_web_fallback_when_uri_association_is_missing(self) -> None:
        shell = SimpleNamespace(ShellExecuteW=MagicMock(return_value=31))
        with patch("studylock.sounds.os.name", "nt"):
            with patch("studylock.sounds.ctypes.windll", SimpleNamespace(shell32=shell), create=True):
                with patch("studylock.sounds.webbrowser.open", return_value=True) as open_web:
                    self.assertEqual(launch_spotify(), "web")
        open_web.assert_called_once()

    def test_spotify_reports_failure_when_desktop_and_web_launch_fail(self) -> None:
        shell = SimpleNamespace(ShellExecuteW=MagicMock(return_value=31))
        with patch("studylock.sounds.os.name", "nt"):
            with patch("studylock.sounds.ctypes.windll", SimpleNamespace(shell32=shell), create=True):
                with patch("studylock.sounds.webbrowser.open", return_value=False):
                    self.assertEqual(launch_spotify(), "failed")


if __name__ == "__main__":
    unittest.main()
