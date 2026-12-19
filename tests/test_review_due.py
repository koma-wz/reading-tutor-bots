"""Regression tests through the same CLI parser and archive as the bot."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skills/reading-tutor/tools/review_due.py"
SPEC = importlib.util.spec_from_file_location("review_due", SCRIPT)
review_due = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review_due)


class ReviewDueTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        books = patch.object(review_due, "BOOKS_DIR", Path(temp.name))
        books.start()
        self.addCleanup(books.stop)
        self.studied_on = date(2026, 1, 1)
        self.cli(0, "--init", "sample", "--title", "测试用书", "--author", "测试", "--source", "测试")

    def cli(self, day, *args):
        today = self.studied_on + timedelta(days=day)
        out = io.StringIO()
        with patch.object(review_due, "today_sh", return_value=today), contextlib.redirect_stdout(out):
            review_due.main(list(args))
        return out.getvalue()

    def record(self, day, stage, score=90, weak=None):
        args = ["--record-review", "sample", "--stage", stage, "--score", str(score)]
        return self.cli(day, *args, *(["--weak", weak] if weak else []))

    def status(self, day):
        return json.loads(self.cli(day, "--status", "--json"))["books"][0]

    def test_day_three_pass_preserves_day_one_retest_and_advances(self):
        self.record(1, "1", 76, "概念 A")
        original_retest = self.status(1)["remedial"]
        out = self.record(3, "3")
        self.assertIn("仍待回炉：2026-01-03  薄弱：概念 A", out)
        state = self.status(3)
        self.assertEqual(state["completed_stages"], ["3"])
        self.assertEqual((state["current_stage"], state["next_review_date"]), ("7", "2026-01-08"))
        self.assertEqual(state["weak_items"], ["概念 A"])
        self.assertEqual(state["remedial"], original_retest)
        due = json.loads(self.cli(3, "--list", "--json"))["due"]
        self.assertEqual([(x["kind"], x["origin_stage"], x["weak_items"]) for x in due],
                         [("remedial", "1", ["概念 A"])])

    def test_day_thirty_cannot_finish_before_pending_retest(self):
        self.record(1, "1", 76, "概念 A")
        self.record(3, "3")
        self.record(7, "7")
        out = self.record(30, "30")
        state = self.status(30)
        self.assertEqual(state["status"], "reviewing")
        self.assertIsNone(state["next_review_date"])
        self.assertTrue(state["remedial"]["active"])
        self.assertNotIn("全部 1/3/7/30 天间隔已完成", out)

        out = self.record(31, "remedial")
        state = self.status(31)
        self.assertEqual(state["status"], "completed")
        self.assertCountEqual(state["completed_stages"], ["1", "3", "7", "30"])
        self.assertFalse(state["remedial"]["active"])
        self.assertIn("全部 1/3/7/30 天间隔已完成", out)

    def test_regular_pass_for_same_stage_can_clear_retest(self):
        self.record(1, "1", 76, "概念 A")
        self.record(2, "1")
        state = self.status(2)
        self.assertFalse(state["remedial"]["active"])
        self.assertEqual(state["weak_items"], [])
        self.assertEqual(state["completed_stages"], ["1"])
        self.assertEqual(state["current_stage"], "3")

    def test_all_regular_passes_finish_normally(self):
        for day in (1, 3, 7, 30):
            self.record(day, str(day))
        self.assertEqual(self.status(30)["status"], "completed")

    def test_missing_stage_without_retest_is_scheduled_after_day_thirty(self):
        self.record(1, "1", 76, "概念 A")
        self.record(3, "3", 76, "概念 B")
        self.record(4, "remedial")
        self.record(7, "7")
        self.record(30, "30")
        state = self.status(30)
        self.assertEqual((state["status"], state["current_stage"]), ("reviewing", "1"))
        self.assertEqual(state["next_review_date"], "2026-02-01")
        self.record(31, "1")
        self.assertEqual(self.status(31)["status"], "completed")


if __name__ == "__main__":
    unittest.main()
