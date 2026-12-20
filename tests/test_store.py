from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.config import load_config
from app.engine import Card
from app.store import Review, Store


class StoreTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.config = load_config()

    def test_round_trip_preserves_state_confusions_review_and_settings(self):
        source = Store(self.root / "source.db", self.config)
        target = Store(self.root / "target.db", self.config)
        now = datetime(2026, 1, 2, 10)
        source.set_values({"new_per_day": 8, "placement_done": True})
        source.record(
            Card("first", 1, date(2026, 1, 3), 0, 1, now, now),
            Review("first", now, now.date(), "recall", False, 5100, "other", True),
            answered_id="second",
        )
        snapshot = source.export()
        target.restore(snapshot, {"first", "second"})
        self.assertEqual(target.export(), snapshot)
        self.assertEqual(target.new_today(now.date()), 1)
        snapshot["items_state"][0]["box"] = -1
        with self.assertRaises(ValueError):
            target.restore(snapshot, {"first", "second"})
        self.assertEqual(target.export(), source.export())

    def test_weekly_backup_rotation(self):
        store = Store(self.root / "progress.db", self.config)
        now = datetime(2026, 1, 2, 10)
        self.assertIsNotNone(store.backup_if_due(now))
        self.assertIsNone(store.backup_if_due(now + timedelta(days=6)))
        for week in range(1, 6):
            self.assertIsNotNone(store.backup_if_due(now + timedelta(weeks=week)))
        self.assertEqual(len(list((self.root / "backups").glob("*.json"))), 4)
