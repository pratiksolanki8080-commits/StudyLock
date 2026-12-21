import unittest
from unittest.mock import MagicMock, call, patch

from studylock.overlay import BORDER, SAGE_DARK, SURFACE_2, StudyOverlay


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
        overlay.root.state.return_value = "normal"
        overlay._hidden_to_tray = False
        overlay._break_resume_to_tray = False
        overlay._restore_focus_window = MagicMock()
        overlay._minimize_to_tray = MagicMock()
        overlay._show_nudge = MagicMock()
        return overlay

    def test_focus_ui_palette_tokens_are_defined(self) -> None:
        self.assertEqual(BORDER, "#29392E")
        self.assertEqual(SURFACE_2, "#17251D")
        self.assertEqual(SAGE_DARK, "#203A2A")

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

    def test_countdown_starts_short_rest_when_focus_reaches_configured_interval(self) -> None:
        overlay = object.__new__(StudyOverlay)
        overlay._finished = False
        overlay._warmup_prompt_open = False
        overlay._break_active = False
        overlay._tick_n = 0
        overlay._last_tick_unix = 100.0
        overlay.mode = "countdown"
        overlay.is_warmup = False
        overlay.break_interval_seconds = 30 * 60
        overlay.break_duration_seconds = 5 * 60
        overlay._next_break_elapsed = 30 * 60
        overlay.final_break_seconds = 8 * 60
        overlay._sync_phone_state = MagicMock(return_value=False)
        overlay._remaining = MagicMock(return_value=30 * 60)
        overlay._elapsed = MagicMock(return_value=30 * 60)
        overlay._start_protected_break = MagicMock()

        with patch("studylock.overlay.time.time", return_value=1900.0):
            overlay._tick()

        overlay._start_protected_break.assert_called_once_with(5, final=False)

    def test_disabled_short_rest_schedule_does_not_trigger(self) -> None:
        overlay = object.__new__(StudyOverlay)
        overlay._finished = False
        overlay._warmup_prompt_open = False
        overlay._break_active = False
        overlay._tick_n = 0
        overlay._last_tick_unix = 100.0
        overlay.mode = "countdown"
        overlay.is_warmup = False
        overlay.break_interval_seconds = 0
        overlay.break_duration_seconds = 5 * 60
        overlay._next_break_elapsed = 0
        overlay.final_break_seconds = 8 * 60
        overlay._sync_phone_state = MagicMock(return_value=False)
        overlay._remaining = MagicMock(return_value=30 * 60)
        overlay._elapsed = MagicMock(return_value=30 * 60)
        overlay._start_protected_break = MagicMock()
        overlay.total = 3600.0
        overlay.timer_lbl = MagicMock()
        overlay.bar = MagicMock()
        overlay.bar_fg = 0
        overlay._zen_mode = False
        overlay._in_pill_mode = False
        overlay.root = MagicMock()

        with patch("studylock.overlay.time.time", return_value=1900.0):
            overlay._tick()

        overlay._start_protected_break.assert_not_called()

    def test_parking_thought_saves_without_dismissing_the_parking_window(self) -> None:
        overlay = object.__new__(StudyOverlay)
        overlay.parking_lot = []
        overlay.phone_lock = None
        overlay.park_btn = MagicMock()
        overlay._park_status_lbl = MagicMock()
        overlay._refresh_parking_items = MagicMock()
        overlay._show_nudge = MagicMock()

        with patch("studylock.overlay.save_parking_lot") as save:
            saved = overlay._save_parking_thought("  review eigenvalues  ")

        self.assertTrue(saved)
        self.assertEqual(overlay.parking_lot, ["review eigenvalues"])
        save.assert_called_once_with(["review eigenvalues"])
        overlay._refresh_parking_items.assert_called_once_with()
        overlay._park_status_lbl.config.assert_called_once()
        overlay._show_nudge.assert_called_once_with("Thought parked — back to your task.")

    def test_rest_start_places_an_opaque_shield_over_focus_controls(self) -> None:
        overlay = self.make_overlay()
        overlay._break_active = False
        overlay._elapsed = MagicMock(return_value=1800.0)
        overlay._remaining = MagicMock(return_value=1800.0)
        overlay._restore_focus_window = MagicMock()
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
        overlay._restore_focus_window.assert_called_once_with(take_focus=True)

    def test_focus_window_minimize_button_hides_it_to_tray_without_stopping_session(self) -> None:
        overlay = object.__new__(StudyOverlay)
        overlay._finished = False
        overlay._tray_icon = MagicMock()
        overlay._start_tray_icon = MagicMock()
        overlay._hidden_to_tray = False
        overlay.root = MagicMock()

        overlay._minimize_to_tray()

        self.assertTrue(overlay._hidden_to_tray)
        overlay.root.withdraw.assert_called_once_with()
        overlay.root.iconify.assert_not_called()
        self.assertFalse(overlay._finished)

    def test_focus_window_restores_from_tray_as_normal_maximized_window(self) -> None:
        overlay = object.__new__(StudyOverlay)
        overlay._finished = False
        overlay._hidden_to_tray = True
        overlay._iconify_queued = False
        overlay.root = MagicMock()

        overlay._restore_focus_window(take_focus=True)

        overlay.root.deiconify.assert_called_once_with()
        overlay.root.state.assert_called_once_with("zoomed")
        overlay.root.lift.assert_called_once_with()
        overlay.root.focus_force.assert_called_once_with()
        self.assertFalse(overlay._hidden_to_tray)

    def test_native_window_minimize_is_forwarded_to_tray_when_available(self) -> None:
        overlay = object.__new__(StudyOverlay)
        overlay._finished = False
        overlay._iconify_queued = False
        overlay.root = MagicMock()
        overlay.root.state.return_value = "iconic"

        overlay._on_focus_window_unmap(MagicMock(widget=overlay.root))

        self.assertTrue(overlay._iconify_queued)
        overlay.root.after_idle.assert_called_once_with(overlay._hide_iconified_focus_window)

    def test_configured_allowed_app_is_permitted_and_unlisted_app_is_not(self) -> None:
        overlay = object.__new__(StudyOverlay)
        overlay.allowed_apps = {"chrome.exe", "code.exe"}
        overlay.blocked_apps = set()

        self.assertTrue(overlay._is_allowed_proc("chrome.exe"))
        self.assertTrue(overlay._is_allowed_proc("Code"))
        self.assertFalse(overlay._is_allowed_proc("discord.exe"))

    def test_global_parking_shortcut_schedules_popup_on_tk_thread(self) -> None:
        overlay = object.__new__(StudyOverlay)
        overlay.root = MagicMock()
        overlay._open_parking_lot = MagicMock()

        overlay._global_park_hotkey()

        overlay.root.after.assert_called_once_with(0, overlay._open_parking_lot)

    def test_warmup_does_not_show_a_misleading_30_minute_break_countdown(self) -> None:
        overlay = object.__new__(StudyOverlay)
        overlay.is_warmup = True
        overlay.schedule_short_breaks = True
        overlay.break_interval_seconds = 1800
        overlay.break_duration_seconds = 300
        overlay.break_hint_lbl = MagicMock()

        overlay._update_break_hint()

        shown = overlay.break_hint_lbl.config.call_args.kwargs["text"]
        self.assertIn("after you finish warm-up", shown)
        self.assertNotIn("NEXT PROTECTED REST IN 30", shown)

    def test_hidden_session_returns_to_tray_after_its_short_rest(self) -> None:
        overlay = self.make_overlay()
        overlay._break_resume_to_tray = True

        with patch("studylock.overlay.stop_sounds"):
            with patch("studylock.overlay.time.time", return_value=200.0):
                overlay._end_protected_break()

        self.assertIn(call(250, overlay._minimize_to_tray), overlay.root.after.call_args_list)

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
