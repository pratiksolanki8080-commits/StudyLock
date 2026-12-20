import unittest
from unittest.mock import MagicMock, patch

from studylock.overlay import StudyOverlay


class ProtectedBreakTests(unittest.TestCase):
    def make_overlay(self):
        overlay = object.__new__(StudyOverlay)
        overlay._finished = False
        overlay.mode = "countdown"
        overlay.total = 3600.0
        overlay.start_unix = 100.0
        overlay.end_unix = 2800.0
        overlay._paused_break_seconds = 0.0
        overlay._break_active = True
        overlay._break_final = False
        overlay._break_started_unix = 100.0
        overlay._break_end_unix = 400.0
        overlay._break_saved_elapsed = 1800.0
        overlay._break_saved_remaining = 1800.0
        overlay._break_frame = MagicMock()
        overlay._break_timer_lbl = MagicMock()
        overlay._break_status_lbl = MagicMock()
        overlay._break_spotify_native = False
        overlay._next_break_elapsed = 1800.0
        overlay.break_interval_seconds = 1800
        overlay.on_break_state = MagicMock()
        overlay.phone_lock = None
        overlay.root = MagicMock()
        overlay._show_nudge = MagicMock()
        return overlay

    def test_countdown_elapsed_uses_remaining_focus_time_and_excludes_phone_pause(self) -> None:
        overlay = self.make_overlay()
        with patch("studylock.overlay.time.time", return_value=1000.0):
            self.assertEqual(overlay._elapsed(), 1800.0)

        # A phone breach shifts the absolute end time by the offline/pause duration.
        overlay.end_unix += 75.0
        with patch("studylock.overlay.time.time", return_value=1075.0):
            self.assertEqual(overlay._elapsed(), 1800.0)

    def test_flowtime_elapsed_excludes_protected_rest_time(self) -> None:
        overlay = self.make_overlay()
        overlay.mode = "flowtime"
        overlay.start_unix = 100.0
        overlay._paused_break_seconds = 300.0
        with patch("studylock.overlay.time.time", return_value=1000.0):
            self.assertEqual(overlay._elapsed(), 600.0)

    def test_rest_start_places_an_opaque_fullscreen_shield_over_focus_controls(self) -> None:
        overlay = self.make_overlay()
        overlay._break_active = False
        overlay._elapsed = MagicMock(return_value=1800.0)
        overlay._remaining = MagicMock(return_value=1800.0)
        overlay._ensure_fullscreen = MagicMock()
        overlay._tick = MagicMock()
        shield, card, actions = MagicMock(), MagicMock(), MagicMock()

        with patch("studylock.overlay.time.time", return_value=2000.0):
            with patch("studylock.overlay.tk.Frame", side_effect=[shield, card, actions]):
                with patch("studylock.overlay.tk.Label", return_value=MagicMock()):
                    with patch("studylock.overlay.tk.Button", return_value=MagicMock()):
                        overlay._start_protected_break(5, final=False)

        shield.place.assert_called_once_with(relx=0, rely=0, relwidth=1, relheight=1)
        self.assertIs(overlay._break_frame, shield)
        self.assertTrue(overlay._break_active)
        self.assertEqual(overlay._break_end_unix, 2300.0)
        overlay.on_break_state.assert_called_once_with(True)
        overlay._ensure_fullscreen.assert_called_once_with()

    @patch("studylock.overlay.stop_sounds")
    @patch("studylock.overlay.pause_spotify_media", return_value=True)
    def test_ending_short_rest_resumes_countdown_and_pauses_spotify(self, pause_spotify, _stop) -> None:
        overlay = self.make_overlay()
        overlay._break_spotify_native = True

        with patch("studylock.overlay.time.time", return_value=200.0):
            overlay._end_protected_break()

        self.assertFalse(overlay._break_active)
        self.assertEqual(overlay.end_unix, 2000.0)
        self.assertEqual(overlay._paused_break_seconds, 100.0)
        self.assertEqual(overlay._next_break_elapsed, 3600.0)
        pause_spotify.assert_called_once_with()
        overlay.on_break_state.assert_called_once_with(False)
        overlay.root.after.assert_called_once_with(100, overlay._tick)

    @patch("studylock.overlay.stop_sounds")
    def test_ending_final_rest_finishes_focus_only_after_rest(self, _stop) -> None:
        overlay = self.make_overlay()
        overlay._break_final = True
        overlay._finish = MagicMock()

        with patch("studylock.overlay.time.time", return_value=400.0):
            overlay._end_protected_break()

        overlay._finish.assert_called_once_with(held=True, computed_break_minutes=5)
        self.assertFalse(overlay._break_active)
        overlay.on_break_state.assert_called_once_with(False)


if __name__ == "__main__":
    unittest.main()
