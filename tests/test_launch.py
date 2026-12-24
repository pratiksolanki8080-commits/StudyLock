import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from studylock.games.games_core import _game_aim, _game_snake
from studylock.overlay import StudyOverlay
from studylock.sounds import SPOTIFY_STORE, SPOTIFY_URI, launch_spotify


class LaunchTests(unittest.TestCase):
    def setUp(self):
        self.ui = object.__new__(StudyOverlay)
        self.ui._break_active = True
        self.ui._finished = False
        self.ui._break_final = False
        self.ui._break_end_unix = float("inf")
        self.ui._break_spotify_native = False
        self.ui._spotify_attempts = 0
        self.ui.blocked_apps = set()
        self.ui.allowed_apps = {"code.exe"}
        self.ui._break_status_lbl = MagicMock()
        self.ui._break_frame = MagicMock()
        self.ui._restore_focus_window = MagicMock()
        self.ui.root = MagicMock()

    def test_store_fallback_after_missing_uri(self):
        execute = MagicMock(side_effect=[31, 40])
        shell = SimpleNamespace(shell32=SimpleNamespace(ShellExecuteW=execute))
        with patch("studylock.sounds.os.name", "nt"), patch(
            "studylock.sounds.ctypes.windll", shell, create=True
        ):
            self.assertEqual(launch_spotify(), "desktop")
        self.assertEqual([c.args[2] for c in execute.call_args_list], [SPOTIFY_URI, SPOTIFY_STORE])

    @patch("studylock.sounds.webbrowser.open")
    def test_no_web_fallback_when_disallowed(self, browser):
        with patch("studylock.sounds.os.name", "posix"):
            self.assertEqual(launch_spotify(allow_web=False), "failed")
        browser.assert_not_called()

    @patch("studylock.overlay.launch_spotify", side_effect=["desktop", "failed"])
    def test_retry_retains_native_pause_and_app_rules(self, launch):
        self.ui._open_break_spotify()
        launch.assert_called_once_with(prefer_store=False, allow_web=False)
        self.ui._open_break_spotify()
        launch.assert_called_with(prefer_store=True, allow_web=False)
        self.assertTrue(self.ui._break_spotify_native)
        self.assertEqual(self.ui.allowed_apps, {"code.exe"})

    @patch("studylock.overlay.launch_spotify")
    def test_explicit_block_and_expired_rest_win(self, launch):
        self.ui.blocked_apps.add("spotify.exe")
        self.ui._open_break_spotify()
        self.ui.blocked_apps.clear()
        self.ui._break_end_unix = 0
        self.ui._open_break_spotify()
        launch.assert_not_called()

    @patch("studylock.overlay.raise_spotify_window")
    def test_late_activation_does_not_cover_focus(self, activate):
        self.ui._break_spotify_native = True
        self.ui._break_active = False
        self.ui._raise_break_spotify()
        activate.assert_not_called()

    @patch("studylock.overlay.tk.Toplevel")
    def test_games_only_in_final_rest_and_single_instance(self, window):
        self.ui._open_rest_game("Snake")
        self.ui._break_final = True
        self.ui._rest_game = MagicMock()
        self.ui._open_rest_game("Aim Rush")
        self.ui._rest_game.lift.assert_called_once()
        self.ui._break_end_unix = 0
        self.ui._open_rest_game("Snake")
        window.assert_not_called()

    @patch("studylock.overlay.tk.Button")
    @patch("studylock.overlay.tk.Toplevel")
    @patch("studylock.games.games_core._game_snake")
    def test_game_lifetime_bound_to_shield(self, snake, window, button):
        self.ui._break_final = True
        self.ui._rest_game = None
        self.ui._open_rest_game("Snake")
        self.assertIs(window.call_args.args[0], self.ui._break_frame)
        snake.assert_called_once_with(window.return_value)

    @patch("studylock.games.games_core.tk.Label")
    @patch("studylock.games.games_core.tk.Canvas")
    @patch("studylock.games.games_core.random.randint", return_value=100)
    @patch("studylock.games.games_core.time.monotonic", return_value=0)
    def test_aim_rejects_square_corner_and_stops(self, clock, rng, canvas, label):
        win = MagicMock()
        _game_aim(win)
        click = canvas.return_value.bind.call_args.args[1]
        click(SimpleNamespace(x=127, y=127))
        click(SimpleNamespace(x=100, y=100))
        clock.return_value = 31
        click(SimpleNamespace(x=100, y=100))
        win.after.call_args.args[1]()
        self.assertIn("50%", label.return_value.config.call_args.kwargs["text"])
        self.assertEqual(win.after.call_count, 1)

    @patch("studylock.games.games_core.tk.Label")
    @patch("studylock.games.games_core.tk.Canvas")
    def test_snake_speeds_up_after_first_apple(self, canvas, label):
        win = MagicMock()
        _game_snake(win)
        for _ in range(4):
            win.after.call_args.args[1]()
        self.assertLess(win.after.call_args.args[0], 155)
        self.assertIn("Apples  1", label.return_value.config.call_args.kwargs["text"])

    @patch("studylock.overlay.draw_qr_on_canvas")
    @patch("studylock.overlay.tk")
    def test_offline_confirmation_requires_delay_and_rechecks_pairing(self, tk, draw):
        self.ui.phone_lock = MagicMock()
        status = {"connected": False, "paired": False}
        self.ui.phone_lock.check_status.return_value = status
        self.ui.require_phone_lock = True
        self.ui._skipped_phone_req = self.ui._in_pill_mode = False
        self.ui._phone_qr_frame = self.ui.adb_blocker = None
        self.ui.urge_count = 0
        self.ui._open_phone_qr_card()
        tk.Button.call_args.kwargs["command"]()
        button = tk.Button.return_value
        for _ in range(15):
            self.assertFalse(self.ui._skipped_phone_req)
            self.assertEqual(button.after.call_args.args[0], 1000)
            button.after.call_args.args[1](*button.after.call_args.args[2:])
        status["paired"] = True
        button.configure.call_args.kwargs["command"]()
        self.assertFalse(self.ui._skipped_phone_req)
        self.assertEqual(self.ui.urge_count, 0)
