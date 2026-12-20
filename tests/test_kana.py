from random import Random
from unittest import TestCase

from app.content import load_catalog
from app.engine import Card
from app.exercises import EXERCISES, accepted_romaji, normalize


class KanaTests(TestCase):
    def setUp(self):
        self.catalog = load_catalog()

    def test_variants_and_normalization(self):
        variants = {"し": "ＳＩ", "つ": "tu", "ふ": "hu", "ち": "ti",
                    "しゃ": "sya", "じゅ": "zyu", "ぢ": "di", "づ": "du", "を": "o"}
        for kana, romanization in variants.items():
            with self.subTest(kana=kana):
                item = self.catalog.by_glyph[kana]
                self.assertIn(normalize(romanization), accepted_romaji(item))
        item = self.catalog.by_glyph["ティ"]
        self.assertEqual(accepted_romaji(item), {"ti"})

    def test_choice_variants_have_no_ambiguous_distractors(self):
        for item in self.catalog.items.values():
            for exercise_id in ("recognize", "recall"):
                with self.subTest(item=item.id, exercise=exercise_id):
                    exercise = EXERCISES[exercise_id]
                    question = exercise.ask(item, self.catalog, Random(7), 4)
                    labels = {choice.label for choice in question.choices}
                    self.assertEqual(len(labels), 4)
                    self.assertTrue(exercise.evaluate(question, question.correct).correct)
                    mistake = next(choice for choice in question.choices if choice.label != question.correct)
                    self.assertEqual(exercise.evaluate(question, mistake.label).answered_id, mistake.item_id)

    def test_real_written_confusion_and_unknown(self):
        exercise = EXERCISES["write"]
        question = exercise.ask(self.catalog.by_glyph["ね"], self.catalog, Random(3), 4)
        result = exercise.evaluate(question, "me")
        self.assertFalse(result.correct)
        self.assertEqual(result.answered_id, self.catalog.by_glyph["め"].id)
        self.assertIsNone(exercise.evaluate(question, None).answered_id)

    def test_unlock_chain_and_hiragana_independence(self):
        base = [i for i in self.catalog.items.values() if i.datos["script"] == "hiragana" and i.datos["group"] == "base"]
        partial = {i.id: Card(i.id, box=2) for i in base[:36]}
        self.assertNotIn("hiragana:dakuten", self.catalog.unlocks(partial, 80, 2))
        partial[base[36].id] = Card(base[36].id, box=2)
        unlocked = self.catalog.unlocks(partial, 80, 2)
        self.assertIn("hiragana:dakuten", unlocked)
        self.assertIn("hiragana:handakuten", unlocked)
        self.assertNotIn("hiragana:yoon", unlocked)
        self.assertNotIn("katakana:dakuten", unlocked)
