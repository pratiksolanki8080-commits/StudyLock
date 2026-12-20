import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studylock import session


class ReviewPlannerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.queue_file = self.root / "review_queue.json"
        self.state_dir = self.root / "StudyLock"

    def test_schedule_uses_next_day_then_three_day_interval(self) -> None:
        note = self.root / "recall.md"
        note.write_text("What I remember", encoding="utf-8")
        start = dt.datetime(2026, 12, 20, 10, 0)
        with patch.object(session, "REVIEW_QUEUE_FILE", self.queue_file), patch.object(session, "STATE_DIR", self.state_dir):
            task = session.schedule_recall_reviews("Cell biology", note, now=start)
            self.assertIsNotNone(task)
            self.assertEqual(task["due_date"], "2026-12-21")
            due = session.load_review_queue(today=dt.date(2026, 12, 21))
            self.assertEqual(len(due["due"]), 1)

            updated = session.record_review_result(task["id"], True, now=dt.datetime(2026, 12, 21, 9, 0))
            self.assertEqual(updated["stage"], 1)
            self.assertEqual(updated["due_date"], "2026-12-24")
            self.assertEqual(session.load_review_queue(today=dt.date(2026, 12, 22))["upcoming"][0]["topic"], "Cell biology")

    def test_difficult_recall_returns_topic_to_next_day(self) -> None:
        note = self.root / "recall.md"
        note.write_text("Recall note", encoding="utf-8")
        start = dt.datetime(2026, 12, 20, 10, 0)
        with patch.object(session, "REVIEW_QUEUE_FILE", self.queue_file), patch.object(session, "STATE_DIR", self.state_dir):
            task = session.schedule_recall_reviews("Organic chemistry", note, now=start)
            updated = session.record_review_result(task["id"], False, now=dt.datetime(2026, 12, 21))
            self.assertEqual(updated["stage"], 0)
            self.assertEqual(updated["due_date"], "2026-12-22")
            self.assertEqual(updated["last_result"], "needs-practice")

    def test_four_successful_reviews_mark_topic_mastered(self) -> None:
        note = self.root / "recall.md"
        note.write_text("Recall note", encoding="utf-8")
        dates = [
            dt.datetime(2026, 12, 21),
            dt.datetime(2026, 12, 24),
            dt.datetime(2026, 12, 31),
            dt.datetime(2027, 1, 14),
        ]
        with patch.object(session, "REVIEW_QUEUE_FILE", self.queue_file), patch.object(session, "STATE_DIR", self.state_dir):
            task = session.schedule_recall_reviews("Data structures", note, now=dt.datetime(2026, 12, 20))
            for reviewed_at in dates:
                task = session.record_review_result(task["id"], True, now=reviewed_at)
            self.assertEqual(task["status"], "mastered")
            mastered = session.load_review_queue(today=dt.date(2027, 2, 1))
            self.assertEqual(len(mastered["mastered"]), 1)
            self.assertEqual(len(mastered["due"]), 0)


if __name__ == "__main__":
    unittest.main()
