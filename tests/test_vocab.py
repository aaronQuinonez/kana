from collections import Counter
from datetime import timedelta
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.config import load_config
from app.content import load_catalog
from app.engine import Card, grade
from app.exercises import Question, evaluate_spelling, spellings, vocab_question, word_choices
from app.store import Store
from app.study import Study
from app.vocabulary import POS, public_word
from tests.test_study import StudyClock


class WordTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.config = load_config()
        self.clock = StudyClock()
        self.store = Store(Path(temp.name) / "progress.db", self.config)
        self.study = Study(load_catalog(), self.store, self.config, self.clock, Random(7))
        self.vocab = self.study.vocab

    def test_content_and_distractors(self):
        words = self.vocab.items
        self.assertEqual(len(words), 1365)
        self.assertEqual(len({(w.datos["jp"], w.datos["reading"]) for w in words.values()}), len(words))
        self.assertEqual(set(self.vocab.by_pos), set(POS))
        self.assertEqual(len(POS), 16)
        self.assertEqual(words["g1-l03-v001"].datos["reading"], "えいが")
        self.assertTrue(all(w.datos.get("section") == "intro" for w in self.vocab.lessons[1][:49]))
        self.assertEqual(sum(map(self.vocab.ambiguous, words.values())), 74)
        for item in words.values():
            self.assertNotIn("jp", public_word(item))
            self.assertTrue(all(item.datos[k] for k in ("jp", "reading", "es", "pos")))
            self.assertTrue(spellings(item.datos["reading"], self.study.catalog))
            exercise, question = vocab_question(item, self.vocab, self.study.catalog,
                                                self.study.random, self.config, 0, False)
            if self.vocab.ambiguous(item):
                self.assertNotEqual(exercise, "V1")
                self.assertIsNone(word_choices(item, self.vocab, Random(2), 4, recall=False))
            if exercise == "V3":
                self.assertEqual(item.datos["pos"], "interjección")
                continue
            options = [words[choice.item_id].datos for choice in question.choices]
            self.assertEqual({row["pos"] for row in options}, {item.datos["pos"]})
            for key in ("es", "reading"):
                self.assertEqual(len({row[key] for row in options}), 4)

    def test_romaji(self):
        for reading, variants in [("がっこう", ["gakkou", "gakkoo", "gakkō"]),
                                  ("しんせつ", ["sinsetu", "shinnsetsu"]),
                                  ("スポーツ", ["supootsu", "supōtu"]),
                                  ("ざっし", ["zasshi", "zassi"]),
                                  ("まっちゃ", ["matcha", "maccha"]),
                                  ("ほんや", ["honya", "honnya", "hon’ya"])]:
            question = Question("", reading, spellings=spellings(reading, self.study.catalog))
            for spelling in variants:
                self.assertTrue(evaluate_spelling(question, spelling).correct, spelling)
            self.assertFalse(evaluate_spelling(question, None).correct)
            self.assertFalse(evaluate_spelling(question, "x").correct)

    def test_quiz_all_lessons_and_interrupted_test(self):
        for number in range(1, 24):
            page = self.study.start("quiz", lessons=[number])
            self.assertEqual(page["total"], 12)
            self.assertEqual(len(page["options"]), 4)
            self.assertTrue(all(self.vocab.items[key].datos["lesson"] == number
                                for key in self.study.active.queue.pending))
        self.study.answer(page["session"], page["token"], self.study.active.turn.question.correct)
        self.assertEqual(self.study.finish(page["session"])["inferred"], 0)
        self.assertEqual(len(self.store.cards()), 1)

    def test_real_word_timing_and_retry(self):
        self.study.update_preferences(0, 1, 8, 4)
        for elapsed, expected in ((8, 1), (8.001, 0)):
            page = self.study.start("today")
            self.assertEqual(page["stage"], "intro")
            question = self.study.present(page["session"])
            self.clock.seconds += elapsed
            feedback = self.study.answer(page["session"], question["token"], self.study.active.turn.question.correct)
            self.assertEqual(feedback["box"], expected)
        page = self.study.start("today")
        question = self.study.present(page["session"])
        self.study.answer(page["session"], question["token"], None)
        retry = self.study.next_page(page["session"])
        self.assertTrue(retry["retry"])
        feedback = self.study.answer(page["session"], retry["token"], self.study.active.turn.question.correct)
        self.assertEqual(feedback["box"], 1)
        self.assertEqual(self.store.new_today(self.study.today(), "vocab"), 3)

    def test_chain_and_locked_practice(self):
        settings = self.store.settings()
        cards = {}
        for number in range(1, 24):
            rows = self.study.lessons(cards, settings)
            self.assertEqual(sum(r["unlocked"] for r in rows), number)
            words = self.vocab.lessons[number]
            needed = (len(words) * 80 + 99) // 100
            cards.update({w.id: Card(w.id, box=2) for w in words[:needed - 1]})
            self.assertEqual(sum(r["unlocked"] for r in self.study.lessons(cards, settings)), number)
            cards[words[needed - 1].id] = Card(words[needed - 1].id, box=2)
        first = self.study.start("practice", kind="vocab", lessons=[23])
        self.assertEqual(first["word"]["lesson"], 23)
        self.assertNotIn("jp", first["word"])

    def test_quiz_results(self):
        for total in (11, 12, 7, 0):
            self.study.reset()
            page = self.study.start("quiz", lessons=[1])
            seen = set()
            for index in range(12):
                turn = self.study.active.turn
                self.assertFalse(self.study.vocab.ambiguous(turn.item))
                self.assertEqual(page["exercise"], "V1")
                self.clock.seconds += 8.01 if index == 0 else 8
                reply = turn.question.correct if index < total else None
                feedback = self.study.answer(page["session"], page["token"], reply)
                self.assertEqual(feedback, self.study.answer(page["session"], page["token"], reply))
                card = self.store.cards()[turn.item.id]
                expected = (2 if index == 0 else 3) if index < total else 0
                self.assertEqual((card.box, card.lapses, card.new), (expected, int(index >= total), not expected))
                seen.add(turn.item.id)
                page = self.study.next_page(page["session"])
            self.assertEqual((page["stage"], page["correct"], len(seen)), ("summary", total, 12))
            cards = self.store.cards()
            for word in self.vocab.lessons[1]:
                if word.id not in seen:
                    self.assertEqual(cards.get(word.id, Card(word.id)).box, 2 if total >= 11 else 0)
            self.assertEqual(self.store.new_today(self.study.today()), 0)
            self.assertEqual(self.study.vocabulary()["lessons"][1]["unlocked"], total >= 11)

    def test_custom_notes_stuck_import_and_delete(self):
        legacy = json.loads((Path(__file__).parent / "progress-v1.json").read_text())
        self.study.restore(legacy)
        self.assertFalse(set(self.store.cards()) & self.vocab.items.keys())
        fields = {"jp": "猫玉", "reading": "ねこだま", "es": "bola felina", "pos": ""}
        key = self.study.save_word(None, fields, "pista")["id"]
        self.study.save_word(key, dict(fields, es="ovillo felino"), "nueva pista")
        self.study.save_word("g1-l03-v001", None, "cine")
        self.assertIn(key, self.study.plan(self.store.cards(), self.store.settings(), self.study.today()))
        for _ in range(4):
            page = self.study.start("practice", kind="vocab", lessons=[0])
            page = self.study.present(page["session"])
            self.study.answer(page["session"], page["token"], None)
        self.assertEqual(self.study.progress()["stuck"][0]["word"]["id"], key)
        self.assertEqual(self.study.start("stuck")["total"], 1)
        snapshot = self.store.export()
        self.study.reset()
        self.study.restore(snapshot)
        self.assertEqual(self.store.export(), snapshot)
        self.assertEqual(self.study.vocabulary(0)["words"][0]["note"], "nueva pista")
        self.assertEqual(self.store.notes()["g1-l03-v001"], "cine")
        self.assertEqual(self.store.export()["words"][0]["jp"], "猫玉")
        self.study.delete_word(key)
        self.assertNotIn(key, json.dumps(self.store.export()))

    def test_sixty_days_mixed(self):
        cards = {}
        settings = self.store.settings()
        for day in range(60):
            today = self.study.today()
            plan = self.study.plan(cards, settings, today)
            fresh = Counter(self.study.item(key).tipo for key in plan if key not in cards)
            if not day:
                self.assertEqual(fresh, {"kana": 5, "vocab": 8})
            self.assertLessEqual(fresh["kana"], 5)
            self.assertLessEqual(fresh["vocab"], 8)
            self.assertLessEqual(len(plan), 30)
            due = sorted(c.due_date for c in cards.values() if c.due_date <= today)[:30]
            self.assertEqual([cards[key].due_date for key in plan[:len(due)]], due)
            for key in plan:
                cards[key] = grade(cards.get(key, Card(key)), True, 1000, self.clock.now(), self.config)
            self.clock.time += timedelta(days=1)

    def test_limits_across_sessions(self):
        self.study.update_preferences(1, 10, 1, 4)
        page = self.study.start("today")
        for kind in ("kana", "vocab"):
            self.assertEqual(self.study.active.turn.item.tipo, kind)
            page = self.study.present(page["session"])
            self.study.answer(page["session"], page["token"], self.study.active.turn.question.correct)
            page = self.study.next_page(page["session"])
        self.assertEqual(self.study.home()["new"], 0)
        self.clock.time += timedelta(days=1)
        self.assertEqual(self.study.home()["new"], 2)
