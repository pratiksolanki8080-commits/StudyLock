import unittest
from unittest.mock import patch, MagicMock

from studylock.sounds import pause_spotify_media, spotify_pause_powershell_command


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

    @patch("studylock.sounds.subprocess.run", side_effect=TimeoutError("timeout"))
    def test_pause_spotify_handles_media_command_timeout(self, _run) -> None:
        self.assertFalse(pause_spotify_media())


if __name__ == "__main__":
    unittest.main()
