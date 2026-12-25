import unittest
from unittest.mock import MagicMock, patch
from studylock.shortcuts import BROWSERS, SITES, plan_rules
from studylock.pro_ui import StudyLockDesktopApp


class QuickRulesTests(unittest.TestCase):
    def setUp(self):
        self.rules = dict(allowed_apps="Code.exe", blocked_apps="Steam.exe",
                          allowed_sites="example.org", blocked_keywords="shorts",
                          custom_blocked_domains="# keep\nYouTube.com\nreddit.com")

    def test_all_combinations_preserve_unrelated_rules_and_are_repeatable(self):
        for site, sites in SITES.items():
            for browser, apps in BROWSERS.items():
                with self.subTest(site=site, browser=browser):
                    result = self.rules | plan_rules(site, browser, self.rules).updates
                    self.assertEqual(result["allowed_apps"].splitlines(), ["Code.exe", *apps])
                    self.assertEqual(result["allowed_sites"].splitlines(), ["example.org", *sites])
                    self.assertEqual(result["custom_blocked_domains"],
                                     "# keep\nreddit.com" if site == "YouTube" else self.rules["custom_blocked_domains"])
                    self.assertEqual(result["blocked_keywords"], "shorts")
                    self.assertFalse(plan_rules(site, browser, result).updates)

    def test_path_and_case_are_normalized(self):
        self.rules.update(allowed_apps=r'C:\Apps\BRAVE.EXE', allowed_sites="https://www.youtube.com/watch?v=a")
        plan = plan_rules("YouTube", "Brave", self.rules)
        self.assertEqual(plan.updates["allowed_apps"].splitlines()[1:], ["brave_proxy.exe"])
        self.assertEqual(plan.updates["allowed_sites"].splitlines()[1:], ["youtu.be"])

    def test_conflicts_never_silently_override_app_or_parent_domain(self):
        with self.assertRaises(ValueError):
            plan_rules("YouTube", "Microsoft Edge", self.rules | {"blocked_apps": "MSEDGE"})
        plan = plan_rules("Gemini", "Firefox", self.rules | {"custom_blocked_domains": "google.com", "blocked_keywords": "gemini"})
        self.assertNotIn("custom_blocked_domains", plan.updates)
        self.assertEqual(len(plan.warnings), 2)

    def test_undo_preserves_later_manual_edits(self):
        ui = object.__new__(StudyLockDesktopApp)
        ui.root = MagicMock()
        ui._boxes = {"allowed_apps": MagicMock()}
        ui._last_rules = ({"allowed_apps": "old"}, {"allowed_apps": "new"})
        ui._boxes["allowed_apps"].get.return_value = "new\nmanual.exe"
        with patch("studylock.pro_ui.messagebox.showwarning") as warning:
            ui._undo_rules()
            warning.assert_called_once()
        ui._boxes["allowed_apps"].delete.assert_not_called()
