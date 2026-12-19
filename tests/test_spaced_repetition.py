import unittest
from datetime import date

from services.spaced_repetition import ReviewState, schedule_review


class SpacedRepetitionTests(unittest.TestCase):
    def test_good_reviews_grow_intervals(self):
        today = date(2026, 12, 1)
        first, due = schedule_review(ReviewState(), "good", today)
        second, due_second = schedule_review(first, "good", due)
        self.assertEqual(1, first.interval_days)
        self.assertEqual(6, second.interval_days)
        self.assertEqual(date(2026, 12, 2), due)
        self.assertEqual(date(2026, 12, 8), due_second)

    def test_again_resets_repetitions_and_schedules_tomorrow(self):
        state = ReviewState(repetitions=4, ease_factor=2.2, interval_days=12)
        updated, due = schedule_review(state, "again", date(2026, 12, 1))
        self.assertEqual(0, updated.repetitions)
        self.assertEqual(1, updated.interval_days)
        self.assertEqual(date(2026, 12, 2), due)

    def test_ratings_and_invalid_values(self):
        for rating in ("again", "hard", "good", "easy"):
            state, due = schedule_review(ReviewState(), rating, date(2026, 12, 1))
            self.assertGreaterEqual(state.ease_factor, 1.3)
            self.assertGreaterEqual((due - date(2026, 12, 1)).days, 1)
        with self.assertRaises(ValueError):
            schedule_review(ReviewState(), "perfect")
