from dataclasses import replace
from datetime import datetime, timedelta
import unittest

from app.clock import study_day
from app.config import load_config
from app.engine import Card, Queue, build_session, grade, place


class FakeClock:
    """now guarda una fecha y hora de prueba que podemos adelantar sin esperar."""

    def __init__(self):
        self.current = datetime(2026, 1, 1, 12)

    def now(self):
        return self.current

    def move(self, **parts):
        self.current += timedelta(**parts)


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.config = load_config()
        self.clock = FakeClock()

    def test_mixed_limits_and_speed(self):
        from app.engine import mixed_session
        now = self.clock.now()
        old = Card("old", 1, now.date() - timedelta(days=1))
        recent = Card("recent", 1, now.date())
        pools = [(["a", "b", "c"], 2), (["d", "e"], 1)]
        self.assertEqual(mixed_session([recent, old], pools, now.date(), 5),
                         ("old", "recent", "a", "d", "b"))
        self.assertEqual(mixed_session([recent, old], pools, now.date(), 1), ("old",))
        for ms, expected in [(8000, 2), (8001, 1)]:
            self.assertEqual(grade(old, True, ms, now, self.config, fast_ms=8000).box, expected)

    def test_sixty_days(self):
        card = Card("card")
        start = self.clock.now().date()
        reviews = []
        for elapsed in range(60):
            today = study_day(self.clock.now(), self.config.day_starts_hour)
            if card.box == 0 or card.due_date <= today:
                reviews.append(elapsed)
                card = grade(card, True, 3000, self.clock.now(), self.config)
                self.assertEqual(card.due_date, today + timedelta(days=self.config.intervals_days[card.box]))
            self.clock.move(days=1)
        self.assertEqual(reviews, [0, 1, 4, 11, 25, 55])
        self.assertEqual(card.box, 5)
        self.assertEqual(card.due_date, start + timedelta(days=85))

    def test_fast_slow_failure_and_recovery(self):
        now = self.clock.now()
        original = Card("card", box=3)
        self.assertEqual(grade(original, True, 6000, now, self.config).box, 4)
        self.assertEqual(grade(original, True, 6001, now, self.config).box, 3)
        failed = grade(original, False, 0, now, self.config)
        self.assertEqual((failed.box, failed.lapses, failed.streak), (1, 1, 0))
        self.assertEqual(failed.due_date, now.date() + timedelta(days=1))
        recovered = grade(failed, True, 1000, now + timedelta(days=1), self.config, retry=True)
        self.assertEqual((recovered.box, recovered.due_date, recovered.streak), (1, failed.due_date, 0))
        slow_new = grade(Card("new"), True, 9000, now, self.config)
        self.assertEqual(slow_new.box, 0)
        self.assertEqual(slow_new.due_date, now.date() + timedelta(days=1))
        self.assertIsNotNone(slow_new.first_seen)
        self.assertEqual(original.box, 3)

    def test_session_bounds_deduplication_and_priority(self):
        now = self.clock.now()
        today = now.date()
        old = Card("old", box=2, due_date=today - timedelta(days=3), streak=3)
        recent = Card("recent", box=1, due_date=today, streak=4)
        failed = Card("failed", box=1, due_date=today, lapses=1)
        future = replace(old, item_id="future", due_date=today + timedelta(days=1))
        # eligible contiene IDs que la capa de contenido permite introducir.
        eligible = ["new1", "new1", "new2", "new3", "new4", "future"]
        cards = [recent, future, failed, recent, old]
        planned = build_session(cards, eligible, today, limit=5, new_limit=2)
        self.assertEqual(planned, ("old", "failed", "recent", "new1", "new2"))
        self.assertEqual(build_session(cards, eligible, today, limit=2, new_limit=0), ("old", "failed"))
        self.assertEqual(build_session([old], eligible, today, limit=1, new_limit=3), ("old",))

    def test_retries_after_three_to_five_other_questions(self):
        queue = Queue(("a", "b", "c", "d", "e", "f"))
        first, queue = queue.draw()
        queue = queue.answered(first, correct=False, gap=3)
        drawn = []
        for _ in range(4):
            entry, queue = queue.draw()
            drawn.append((entry.item_id, entry.retry))
            queue = queue.answered(entry, correct=True, gap=5)
        self.assertEqual(drawn, [("b", False), ("c", False), ("d", False), ("a", True)])
        self.assertEqual(queue.remaining, 2)

    def test_repeat_until_right_even_in_short_sessions(self):
        entry, queue = Queue(("a",)).draw()
        queue = queue.answered(entry, correct=False, gap=5)
        for correct in (False, True):
            entry, queue = queue.draw()
            self.assertEqual((entry.item_id, entry.retry), ("a", True))
            queue = queue.answered(entry, correct, gap=5)
        self.assertEqual(queue.remaining, 0)

    def test_retry_gaps_when_many_errors_compete(self):
        from random import Random

        random = Random(0)
        queue = Queue(tuple(str(index) for index in range(200)))
        failed_at = {}
        while queue.pending:
            entry, queue = queue.draw()
            if entry.retry:
                gap = queue.attempts - failed_at[entry.item_id]
                self.assertIn(gap, range(3, 6))
            correct = random.random() >= 0.9
            if not correct:
                failed_at[entry.item_id] = queue.attempts + 1
            queue = queue.answered(entry, correct, random.randint(3, 5))

    def test_local_day_boundary_and_placement(self):
        now = self.clock.now()
        self.assertEqual(study_day(now.replace(hour=3, minute=59), 4), now.date() - timedelta(days=1))
        self.assertEqual(study_day(now.replace(hour=4), 4), now.date())
        for correct, elapsed_ms, expected in ((True, 4000, 4), (True, 4001, 2), (False, 1, 0)):
            with self.subTest(expected=expected):
                card = place(Card("card"), correct, elapsed_ms, now, self.config)
                self.assertEqual(card.box, expected)
                if correct:
                    self.assertEqual(card.due_date, now.date() + timedelta(days=self.config.intervals_days[expected]))
                else:
                    self.assertIsNone(card.due_date)
                    self.assertIsNone(card.first_seen)


if __name__ == "__main__":
    unittest.main()
