import unittest
from datetime import date
from studylock.wrapped import weekly_report, render_card


class WrappedTests(unittest.TestCase):
    def test_year_boundary_and_privacy(self):
        rows = [
            {"date": "2026-12-27", "minutes": 10, "held": True},
            {"date": "2026-12-28", "minutes": 40, "held": True, "phone_breaches": 1},
            {"date": "2026-12-28", "minutes": 5, "held": False, "phone_breaches": 2},
            {"date": "2026-12-29", "minutes": 60, "held": True, "block_name": "PRIVATE"},
            {"date": "2027-01-03", "minutes": 200, "held": True},
        ]
        data = {"sessions": rows, "days": {"2026-12-28": {"goals": [
            {"completed": True, "text": "SECRET"}, {"completed": False}]}}}
        w = weekly_report(date(2026, 12, 30), data=data)
        self.assertEqual((w.total, w.completed, w.alerts, w.streak), (105, 2, 3, 3))
        self.assertEqual((w.done, w.goals, w.best), (1, 2, "Tuesday"))
        self.assertEqual(len(w.history), 84)
        self.assertEqual(w.history[-8], 10)
        self.assertNotIn("PRIVATE", repr(w))
        self.assertNotIn("SECRET", repr(w))
        self.assertEqual(render_card(w).size, (1080, 1080))
        prior = weekly_report(date(2027, 1, 4), previous=True, data=data)
        self.assertEqual(prior.total, 305)
        self.assertEqual(prior.streak, 1)

    def test_bad_rows_and_empty_week(self):
        w = weekly_report(date(2026, 12, 24), data={"sessions": [
            None, {}, {"date": "x", "minutes": 15}, {"date": "2026-12-24", "minutes": "invalid"},
            {"date": "2026-12-24", "minutes": -90}]})
        self.assertEqual((w.total, w.streak, w.best), (0, 0, "No sessions yet"))
        self.assertFalse(render_card(w).info)

    def test_last_week_does_not_carry_streak_over_missed_sunday(self):
        data = {"sessions": [{"date": "2026-12-19", "minutes": 10}]}
        self.assertEqual(weekly_report(date(2026, 12, 21), True, data).streak, 0)
