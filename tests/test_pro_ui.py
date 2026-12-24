import unittest
from unittest.mock import MagicMock, patch

from studylock.pro_ui import StudyLockDesktopApp, _domain, _lines, _profile_requires_phone_scan, _show_only_page


class FakePage:
    def __init__(self) -> None:
        self.visible = True
        self.raised = 0

    def grid(self) -> None:
        self.visible = True

    def grid_remove(self) -> None:
        self.visible = False

    def tkraise(self) -> None:
        self.raised += 1


class DesktopUiHelperTests(unittest.TestCase):
    def test_domain_normalizes_scheme_www_and_path(self) -> None:
        self.assertEqual(_domain("https://www.example.com/study/page"), "example.com")

    def test_domain_removes_a_port(self) -> None:
        self.assertEqual(_domain("http://example.com:8080/path"), "example.com")

    def test_lines_removes_comments_blanks_and_duplicates(self) -> None:
        self.assertEqual(
            _lines("alpha.exe\n\n# ignore\nbeta.exe\nalpha.exe\n"),
            ["alpha.exe", "beta.exe"],
        )

    def test_only_exam_crunch_requires_phone_pairing(self) -> None:
        self.assertFalse(_profile_requires_phone_scan("gentle"))
        self.assertFalse(_profile_requires_phone_scan("deep"))
        self.assertTrue(_profile_requires_phone_scan("crunch"))

    def test_show_only_page_hides_all_other_dashboard_pages(self) -> None:
        pages = {name: FakePage() for name in ("Home", "Focus", "Statistics")}
        _show_only_page(pages, "Home")
        self.assertTrue(pages["Home"].visible)
        self.assertFalse(pages["Focus"].visible)
        self.assertFalse(pages["Statistics"].visible)
        self.assertEqual(pages["Home"].raised, 1)

        _show_only_page(pages, "Statistics")
        self.assertFalse(pages["Home"].visible)
        self.assertFalse(pages["Focus"].visible)
        self.assertTrue(pages["Statistics"].visible)
        self.assertEqual(pages["Statistics"].raised, 1)

    def test_show_only_page_rejects_unknown_page(self) -> None:
        with self.assertRaises(KeyError):
            _show_only_page({"Home": FakePage()}, "Missing")

    def test_close_button_quits_instead_of_hiding_in_tray(self) -> None:
        app = object.__new__(StudyLockDesktopApp)
        app._quit_app = MagicMock()
        app._close()
        app._quit_app.assert_called_once_with()

    def test_dashboard_is_maximized_after_window_creation(self) -> None:
        app = object.__new__(StudyLockDesktopApp)
        app.root = MagicMock()
        app.root.state.return_value = "normal"

        app._maximize_dashboard()

        app.root.state.assert_called_with("zoomed")
        app.root.lift.assert_called_once_with()

    def test_demo_mode_cannot_start_a_real_focus_session(self) -> None:
        app = object.__new__(StudyLockDesktopApp)
        app.demo_mode = True
        app.root = MagicMock()

        with patch("studylock.pro_ui.messagebox.showinfo") as show_info:
            app._start_session()

        show_info.assert_called_once()
        app.root.destroy.assert_not_called()

    def test_demo_mode_does_not_write_user_preferences(self) -> None:
        app = object.__new__(StudyLockDesktopApp)
        app.demo_mode = True

        with patch("studylock.pro_ui._settings_path") as settings_path:
            app._save_preferences()

        settings_path.assert_not_called()


if __name__ == "__main__":
    unittest.main()
