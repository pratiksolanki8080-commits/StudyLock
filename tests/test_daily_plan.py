import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studylock import daily_plan


class DailyPlanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.plan_file = self.root / "daily_plan.json"
        self.app_dir = self.root / "StudyLock"
        self.patch_file = patch.object(daily_plan, "DAILY_PLAN_FILE", self.plan_file)
        self.patch_dir = patch.object(daily_plan, "APP_DIR", self.app_dir)
        self.patch_file.start()
        self.patch_dir.start()
        self.addCleanup(self.patch_file.stop)
        self.addCleanup(self.patch_dir.stop)

    def test_daily_goals_preserve_completion_when_reordered(self) -> None:
        today = dt.date(2026, 12, 20)
        plan = daily_plan.save_daily_goals(["Revise calculus", "Solve 20 questions"], day=today)
        first_id = plan["goals"][0]["id"]
        daily_plan.set_goal_completed(first_id, True, day=today)

        updated = daily_plan.save_daily_goals(
            ["Solve 20 questions", "Revise calculus"], day=today
        )
        revised = next(x for x in updated["goals"] if x["text"] == "Revise calculus")
        self.assertEqual(revised["id"], first_id)
        self.assertTrue(revised["completed"])

    def test_add_goal_ignores_case_insensitive_duplicates(self) -> None:
        today = dt.date(2026, 12, 20)
        daily_plan.save_daily_goals(["Read chapter 3"], day=today)
        self.assertIsNone(daily_plan.add_daily_goal("  read   chapter 3 ", today))
        self.assertEqual(daily_plan.daily_summary(today)["goals_total"], 1)

    def test_weekly_schedule_validates_times_and_reminder_due(self) -> None:
        today = dt.datetime(2026, 12, 21, 9, 30)  # Monday
        daily_plan.save_weekly_schedule(
            enabled=True, days=[0, 1, 2], start_time="08:00", end_time="20:30"
        )
        self.assertEqual(daily_plan.reminder_due(today), "start")
        daily_plan.save_daily_goals(["Study linear algebra"], day=today.date())
        self.assertIsNone(daily_plan.reminder_due(today))
        self.assertEqual(
            daily_plan.reminder_due(today.replace(hour=21, minute=0)), "end"
        )
        daily_plan.save_day_review(day=today.date())
        self.assertIsNone(daily_plan.reminder_due(today.replace(hour=21, minute=5)))

    def test_first_run_weekly_schedule_prompt_can_be_skipped_or_saved(self) -> None:
        self.assertFalse(daily_plan.get_weekly_schedule()["setup_prompted"])
        saved = daily_plan.mark_weekly_schedule_prompted()
        self.assertTrue(saved["setup_prompted"])
        self.assertFalse(daily_plan.get_weekly_schedule()["enabled"])

    def test_saving_weekly_schedule_marks_setup_prompt_complete(self) -> None:
        saved = daily_plan.save_weekly_schedule(
            enabled=True, days=[0, 2, 4], start_time="07:30", end_time="21:00"
        )
        self.assertTrue(saved["setup_prompted"])
        self.assertEqual(saved["days"], [0, 2, 4])

    def test_reminder_is_not_due_on_disabled_weekday(self) -> None:
        daily_plan.save_weekly_schedule(
            enabled=True, days=[1], start_time="08:00", end_time="20:00"
        )
        self.assertIsNone(daily_plan.reminder_due(dt.datetime(2026, 12, 21, 10, 0)))

    def test_pending_previous_day_review_is_returned_once(self) -> None:
        yesterday = dt.date(2026, 12, 19)
        daily_plan.save_daily_goals(["Review physics"], day=yesterday)
        self.assertEqual(
            daily_plan.pending_review_days(today=dt.date(2026, 12, 20)),
            [yesterday],
        )
        daily_plan.save_day_review(reflection="Completed one chapter", day=yesterday)
        self.assertEqual(daily_plan.pending_review_days(today=dt.date(2026, 12, 20)), [])

    def test_session_history_records_start_and_end_times(self) -> None:
        day = dt.date(2026, 12, 20)
        ended = dt.datetime(2026, 12, 20, 11, 30)
        item = daily_plan.record_daily_session(
            block_name="JEE Physics",
            minutes=50,
            held=True,
            ended_at=ended,
        )
        self.assertEqual(item["started_at"], "2026-12-20T10:40:00")
        self.assertEqual(item["ended_at"], "2026-12-20T11:30:00")

    def test_session_totals_and_end_of_day_reflection_are_logged(self) -> None:
        today = dt.date(2026, 12, 20)
        daily_plan.save_daily_goals(
            ["Finish chemistry practice"],
            accountability_partner="Study buddy",
            missed_goal_plan="Move the unfinished task to tomorrow and start with 10 minutes.",
            day=today,
        )
        item = daily_plan.get_daily_plan(today)["goals"][0]
        daily_plan.set_goal_completed(item["id"], True, day=today)
        daily_plan.record_daily_session(
            block_name="Chemistry",
            minutes=50,
            held=True,
            phone_breaches=1,
            day=today,
            ended_at=dt.datetime(2026, 12, 20, 10, 50),
        )
        summary = daily_plan.daily_summary(today)
        self.assertEqual(summary["focus_minutes"], 50)
        self.assertEqual(summary["sessions"], 1)
        self.assertEqual(summary["goals_completed"], 1)
        self.assertEqual(daily_plan.weekly_summary(today)["focus_minutes"], 50)

        saved = daily_plan.save_day_review(
            reflection="The first task took longer than expected.",
            tomorrow_first_step="Open the textbook at exercise 4.",
            day=today,
        )
        self.assertTrue(saved["reviewed_at"])
        self.assertEqual(saved["tomorrow_first_step"], "Open the textbook at exercise 4.")


if __name__ == "__main__":
    unittest.main()
