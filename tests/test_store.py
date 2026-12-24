import json
import sqlite3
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

    def test_v1_migration_and_json_import(self):
        # Recrea una base de la primera versión con el mismo formato que su exportación.
        snapshot = json.loads((Path(__file__).parent / "progress-v1.json").read_text())
        path = self.root / "progress.db"
        db = sqlite3.connect(path)
        with db:
            db.executescript("""
                CREATE TABLE items_state(item_id TEXT PRIMARY KEY, box INTEGER, due_date TEXT,
                    streak INTEGER, lapses INTEGER, first_seen TEXT, last_seen TEXT);
                CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE review_log(id INTEGER PRIMARY KEY, item_id TEXT, ts TEXT, study_date TEXT,
                    exercise TEXT, correct INTEGER, response_ms INTEGER, answer TEXT, introduced INTEGER);
                CREATE TABLE confusions(shown_id TEXT, answered_id TEXT, count INTEGER, last_ts TEXT,
                    PRIMARY KEY(shown_id, answered_id));
                PRAGMA user_version=1;
            """)
            for table in ("items_state", "confusions", "review_log"):
                row = snapshot[table][0]
                db.execute(f"INSERT INTO {table} VALUES ({','.join('?' for _ in row)})", tuple(row.values()))
            Store.write_values(db, snapshot["settings"])
        db.close()
        migrated = Store(path, self.config)
        Store(path, self.config)
        backup, = (self.root / "backups").glob("*.db")
        with sqlite3.connect(backup) as original:
            self.assertEqual(original.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(original.execute("SELECT count(*) FROM review_log").fetchone()[0], 1)
        restored = Store(self.root / "import.db", self.config)
        restored.restore(snapshot, {"kana-hiragana-3042", "kana-hiragana-3044"})
        result = restored.export()
        self.assertEqual(result, migrated.export())
        self.assertEqual(result["schema_version"], 2)
        self.assertEqual(result["items_state"], [dict(snapshot["items_state"][0], item_type="kana")])
        for key in ("confusions", "review_log"):
            self.assertEqual(result[key], snapshot[key])
        for key, value in snapshot["settings"].items():
            self.assertEqual(result["settings"][key], value)
        self.assertEqual(restored.new_today(date(2026, 1, 2), "kana"), 1)

    def test_backup_failure_keeps_version_one(self):
        from unittest.mock import patch
        path = self.root / "progress.db"
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE items_state(item_id TEXT PRIMARY KEY)")
            db.execute("INSERT INTO items_state VALUES ('original')")
            db.execute("PRAGMA user_version = 1")
        with patch.object(Store, "backup_before_migration", side_effect=OSError("sin espacio")):
            with self.assertRaises(OSError):
                Store(path, self.config)
        with sqlite3.connect(path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT * FROM items_state").fetchall(), [("original",)])

    def test_weekly_backup_rotation(self):
        store = Store(self.root / "progress.db", self.config)
        now = datetime(2026, 1, 2, 10)
        self.assertIsNotNone(store.backup_if_due(now))
        self.assertIsNone(store.backup_if_due(now + timedelta(days=6)))
        for week in range(1, 6):
            self.assertIsNotNone(store.backup_if_due(now + timedelta(weeks=week)))
        self.assertEqual(len(list((self.root / "backups").glob("*.json"))), 4)
