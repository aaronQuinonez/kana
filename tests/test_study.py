from datetime import datetime, timedelta
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.config import load_config
from app.content import load_catalog
from app.store import Store
from app.study import Study


class StudyClock:
    def __init__(self):
        self.time = datetime(2026, 1, 1, 12)
        self.seconds = 0.0

    def now(self):
        return self.time

    def timer(self):
        return self.seconds


class StudyTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.config = load_config()
        self.catalog = load_catalog()
        self.store = Store(Path(temp.name) / "progress.db", self.config)
        self.clock = StudyClock()
        self.study = Study(self.catalog, self.store, self.config, self.clock, Random(4))

    def test_placement_only_base_and_thresholds(self):
        page = self.study.start("placement", (), ())
        session = page["session"]
        self.assertEqual(page["total"], 92)
        self.assertEqual(page["exercise"], "write")
        IDs = set()
        for attempt in range(92):
            item = self.catalog.by_glyph[page["prompt"]]
            self.assertEqual(item.datos["group"], "base")
            if attempt < 2:
                answer = item.datos["romaji"]
            elif attempt == 2:
                answer = None
            else:
                answer = next(other.datos["romaji"] for other in self.catalog.items.values()
                              if other.datos["script"] == item.datos["script"]
                              and other.datos["group"] == "base"
                              and other.datos["romaji"] != item.datos["romaji"])
            self.clock.seconds += 4.01 if attempt == 1 else 4.0
            self.study.answer(session, page["token"], answer)
            self.assertEqual(self.store.cards()[item.id].box, (4, 2, 0)[min(attempt, 2)])
            IDs.add(item.id)
            page = self.study.next_page(session)
        self.assertEqual(len(IDs), 92)
        self.assertEqual(page["stage"], "summary")
        self.assertTrue(self.study.home()["placement_done"])
        self.assertEqual(self.store.new_today(self.clock.now().date()), 0)
        self.assertGreater(len(self.study.progress()["confusions"]), 1)

    def test_learn_retry_save_and_prioritize_next_day(self):
        self.store.set_values({"new_per_day_vocab": 0})
        self.study.skip_placement()
        page = self.study.start("today", (), ())
        session = page["session"]
        self.assertEqual(page["total"], 5)
        first = page["kana"]
        page = self.study.present(session)
        wrong = next(choice for choice in page["options"] if choice != self.catalog.by_glyph[first].datos["romaji"])
        feedback = self.study.answer(session, page["token"], wrong)
        self.assertFalse(feedback["correct"])
        self.assertEqual(self.study.answer(session, page["token"], wrong), feedback)

        intervening = 0
        page = self.study.next_page(session)
        while not page["retry"]:
            self.assertEqual(page["stage"], "intro")
            item = self.catalog.by_glyph[page["kana"]]
            page = self.study.present(session)
            self.study.answer(session, page["token"], item.datos["romaji"])
            intervening += 1
            page = self.study.next_page(session)
        self.assertGreaterEqual(intervening, 3)
        reading = self.catalog.by_glyph[first].datos["romaji"]
        self.assertEqual(page["prompt"], reading if page["exercise"] == "recall" else first)
        self.study.answer(session, page["token"], first if page["exercise"] == "recall" else reading)
        self.study.finish(session)
        self.assertEqual(self.store.cards()[self.catalog.by_glyph[first].id].box, 1)
        self.assertEqual(len(self.study.progress()["confusions"]), 1)

        self.clock.time += timedelta(days=1)
        page = self.study.start("today", (), ())
        self.assertEqual(page["prompt"], reading if page["exercise"] == "recall" else first)
        self.assertEqual(self.study.home()["streak"], 1)

    def test_practice_opens_locked_group_and_updates_card(self):
        self.assertNotIn("katakana:extended", self.study.progress()["unlocked"])
        page = self.study.start("practice", ("katakana",), ("extended",))
        item = self.catalog.by_glyph[page["kana"]]
        self.assertEqual(item.datos["group"], "extended")
        page = self.study.present(page["session"])
        self.study.answer(page["session"], page["token"], item.datos["romaji"])
        self.assertEqual(self.store.cards()[item.id].box, 1)
