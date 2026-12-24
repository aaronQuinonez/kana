"""Índices de palabras del libro y propias. La forma original nunca se envía a las vistas."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import unicodedata

from .config import ROOT, Config
from .content import Item
from .engine import Card

POS = {
    "sustantivo": "Sustantivo", "verbo godan": "Verbo de grupo 1 (godan)",
    "verbo ichidan": "Verbo de grupo 2 (ichidan)", "verbo irregular": "Verbo irregular",
    "adjetivo i": "Adjetivo en i", "adjetivo na": "Adjetivo en na",
    "adverbio": "Adverbio", "expresión": "Expresión", "numeral": "Numeral",
    "contador": "Contador", "pronombre": "Pronombre", "sufijo": "Sufijo",
    "partícula": "Partícula", "determinante": "Determinante",
    "conjunción": "Conjunción", "interjección": "Interjección",
}


def validate_word(word):
    if (any(not isinstance(word.get(key), str) or not word[key].strip()
            for key in ("item_id", "jp", "reading", "es"))
            or not re.fullmatch(r"u-[a-zA-Z0-9_-]+", word["item_id"])
            or not isinstance(word.get("pos"), str) or (word["pos"] and word["pos"] not in POS)
            or len(word["reading"]) > 100 or len(word["es"]) > 300
            or not re.fullmatch(r"[ぁ-ゖァ-ヺー]+", word["reading"])
            or re.search("[一-鿿㐀-䶿]", word["es"])):
        raise ValueError("Revisa la lectura en kana, el significado en español y la categoría.")


def load_vocabulary(folder: Path = ROOT / "content") -> dict[str, Item]:
    seen = set()
    items = {}
    for lesson in range(1, 24):
        path = folder / ("genki1" if lesson <= 12 else "genki2") / f"L{lesson:02}.json"
        entries = json.loads(path.read_text(encoding="utf-8"))["vocab"]
        for row in sorted(entries, key=lambda row: row.get("section") != "intro"):
            key = row["jp"], row["reading"]
            if key in seen:
                continue
            seen.add(key)
            if (not all(row[field].strip() for field in ("id", "jp", "reading", "es", "pos"))
                    or row["pos"] not in POS or row["id"] in items):
                raise ValueError(f"Vocabulario inválido en L{lesson:02}.")
            items[row["id"]] = Item(row["id"], "vocab", {**row, "lesson": lesson})
    return items


def reading_key(text):
    return unicodedata.normalize("NFKC", text).replace("/", "／")


def public_word(item):
    data = item.datos
    return {"id": item.id, "reading": data["reading"], "es": data["es"],
            "pos": data["pos"], "label": POS.get(data["pos"], "Sin categoría"),
            "lesson": data["lesson"]}


class Vocabulary:
    def __init__(self, book, own):
        self.items = dict(book)
        self.lessons = defaultdict(list)
        self.by_pos = defaultdict(list)
        readings = Counter()
        for row in own:
            key = row["item_id"]
            self.items[key] = Item(key, "vocab", {**row, "lesson": 0})
        for item in self.items.values():
            data = item.datos
            self.lessons[data["lesson"]].append(item)
            self.by_pos[data["pos"]].append(item)
            readings.update(set(reading_key(data["reading"]).split("／")))
        self.homophones = {key for key, count in readings.items() if count > 1}

    def ambiguous(self, item):
        return any(key in self.homophones for key in reading_key(item.datos["reading"]).split("／"))

    def lesson_progress(self, cards: dict[str, Card], config: Config, earned: int):
        rows = []
        for number, words in self.lessons.items():
            if not number:
                continue
            passed = sum(word.id in cards and cards[word.id].box >= config.unlock_min_box for word in words)
            unlocked = number <= earned
            rows.append({"lesson": number, "total": len(words), "passed": passed, "unlocked": unlocked})
            if unlocked and passed * 100 >= config.unlock_percent * len(words):
                earned = max(earned, number + 1)
        return rows
