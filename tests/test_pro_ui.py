import unittest

from studylock.pro_ui import _domain, _lines, _profile_requires_phone_scan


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


if __name__ == "__main__":
    unittest.main()
