import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from database import TutorDatabase
from services.curriculum import load_curriculum


ROOT = Path(__file__).resolve().parents[1]


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "tutor.sqlite3"
        self.db = TutorDatabase(self.path)
        self.lessons = load_curriculum(ROOT / "data" / "curriculum.json")
        self.db.initialize(self.lessons)

    def tearDown(self):
        self.directory.cleanup()

    def test_initialization_is_idempotent_and_seeds_all_content(self):
        self.db.initialize(self.lessons)
        self.assertEqual(45, self.db.lesson_count())
        cards = self.db.vocabulary_for_user(99, lesson_day=1)
        self.assertEqual(4, len(cards))
        self.assertIn("pronunciation_bn", cards[0])
        self.assertIn("alternatives", cards[0])

    def test_lesson_progress_survives_database_reopen(self):
        self.db.advance_lesson(99, 1, 5)
        reopened = TutorDatabase(self.path)
        self.assertEqual(5, reopened.lesson_progress(99, 1)["current_step"])
        self.assertEqual(1, reopened.current_day(99))
        reopened.advance_lesson(99, 1, 0, completed=True)
        self.assertEqual(2, reopened.current_day(99))

    def test_wrong_answer_is_recorded_and_due_for_revision(self):
        self.db.ensure_user(99, 15, 45, "Asia/Dhaka")
        card = self.db.vocabulary_for_user(99, lesson_day=1)[0]
        today = date(2026, 12, 1)
        self.db.record_answer(99, card["id"], "ar_bn", "ভুল উত্তর", False, today)
        progress = self.db.progress(99, today + timedelta(days=1))
        self.assertEqual(1, progress["due"])
        due_cards = self.db.due_vocabulary(99, today + timedelta(days=1))
        self.assertEqual(card["id"], due_cards[0]["id"])
        with self.db.connect() as conn:
            self.assertEqual(1, conn.execute(
                "SELECT incorrect_count FROM vocabulary_progress WHERE user_id=99"
            ).fetchone()[0])
            self.assertEqual(1, conn.execute(
                "SELECT COUNT(*) FROM mistake_history WHERE user_id=99"
            ).fetchone()[0])

    def test_mastered_requires_repeated_successful_recall(self):
        card = self.db.vocabulary_for_user(99, lesson_day=1)[0]
        today = date(2026, 12, 1)
        self.db.record_answer(99, card["id"], "ar_bn", "correct", True, today)
        with self.db.connect() as conn:
            self.assertEqual(0, conn.execute(
                "SELECT mastered FROM vocabulary_progress WHERE user_id=99"
            ).fetchone()[0])
        self.db.record_answer(99, card["id"], "ar_bn", "correct", True, today + timedelta(days=1))
        self.db.record_answer(99, card["id"], "ar_bn", "correct", True, today + timedelta(days=7))
        with self.db.connect() as conn:
            self.assertEqual(1, conn.execute(
                "SELECT mastered FROM vocabulary_progress WHERE user_id=99"
            ).fetchone()[0])

    def test_rating_can_adjust_interval_without_duplicate_attempt(self):
        card = self.db.vocabulary_for_user(99, lesson_day=1)[0]
        today = date(2026, 12, 1)
        self.db.record_answer(99, card["id"], "ar_bn", "correct", True, today)
        before = {"repetitions": 0, "ease_factor": 2.5, "interval_days": 0}
        self.db.apply_review_rating(99, card["id"], before, "easy", today)
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT repetitions,interval_days FROM vocabulary_progress WHERE user_id=99"
            ).fetchone()
            self.assertEqual((1, 1), tuple(row))
            self.assertEqual(1, conn.execute(
                "SELECT COUNT(*) FROM quiz_attempts WHERE user_id=99"
            ).fetchone()[0])

    def test_backup_restore_checks_and_restores_database(self):
        backup = Path(self.directory.name) / "backup.sqlite3"
        self.db.ensure_user(99, 15, 45, "Asia/Dhaka")
        self.db.backup(backup)
        with self.db.connect() as conn:
            conn.execute("DELETE FROM user_settings")
        self.db.restore(backup)
        self.assertEqual(99, self.db.settings(99)["user_id"])

    def test_daily_streak_comes_from_recorded_activity(self):
        today = date(2026, 12, 2)
        self.db.mark_lesson_activity(99, 1, today - timedelta(days=1))
        self.db.mark_lesson_activity(99, 2, today)
        self.assertEqual(2, self.db.progress(99, today)["streak"])
