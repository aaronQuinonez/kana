"""Registro de ejercicios y evaluación de respuestas."""

from dataclasses import dataclass
from random import Random
import unicodedata
from typing import Callable

from .content import Catalog, Item
from .vocabulary import reading_key

# Las equivalencias se atan a la grafía para que ティ y チ puedan seguir diferenciándose.
VARIANTS = {
    "し": ("si",), "ち": ("ti",), "つ": ("tu",), "ふ": ("hu",),
    "じ": ("zi",), "ぢ": ("di", "zi"), "づ": ("du",), "を": ("o",),
    "しゃ": ("sya",), "しゅ": ("syu",), "しょ": ("syo",),
    "ちゃ": ("tya", "cya"), "ちゅ": ("tyu", "cyu"), "ちょ": ("tyo", "cyo"),
    "じゃ": ("zya", "jya"), "じゅ": ("zyu", "jyu"), "じょ": ("zyo", "jyo"),
}


@dataclass(frozen=True)
class Choice:
    label: str      # Texto clicable que el usuario enviará como respuesta.
    item_id: str    # Identificador de la ficha a la que alude la opción.


@dataclass(frozen=True)
class Question:
    prompt: str                              # Texto mostrado en el centro de la pantalla.
    correct: str                             # Solución que el servidor revela al calificar.
    choices: tuple[Choice, ...] = ()          # Botones que se ofrecen en una selección.
    accepted: frozenset[str] = frozenset()    # Respuestas válidas en una pregunta escrita.
    spellings: tuple = ()  # Secuencias de sílabas permitidas para una palabra.
    written_neighbors: dict[str, str] | None = None  # Respuestas escritas que identifican otro kana.


@dataclass(frozen=True)
class Evaluation:
    correct: bool                    # Indica si la respuesta se acepta.
    answered_id: str | None = None   # Otra ficha identificada en una respuesta equivocada.


@dataclass(frozen=True)
class Exercise:
    types: frozenset[str]  # Tipos de ítem que admite este ejercicio.
    ask: Callable[[Item, Catalog, Random, int], Question]
    evaluate: Callable[[Question, str | None], Evaluation]


def normalize(answer: str) -> str:
    """Normaliza mayúsculas, espacios alrededor y letras latinas de ancho completo."""
    return unicodedata.normalize("NFKC", answer).strip().casefold()


def accepted_romaji(item: Item) -> set[str]:
    """Devuelve el rōmaji canónico y las variantes de esta grafía."""
    glyph = item.datos["kana"]
    hiragana = "".join(chr(ord(char) - 0x60) if "ァ" <= char <= "ヶ" else char for char in glyph)
    return {item.datos["romaji"], *VARIANTS.get(hiragana, ())}


def same_script(item: Item, catalog: Catalog) -> list[Item]:
    return [other for other in catalog.items.values()
            if other.id != item.id and other.tipo == item.tipo and other.datos["script"] == item.datos["script"]]


def multiple_choice(item: Item, catalog: Catalog, random: Random, count: int, *, recall: bool) -> Question:
    # attribute indica si los botones muestran grafías o su romanización.
    attribute = "kana" if recall else "romaji"
    prompt = item.datos["romaji" if recall else "kana"]
    answer = item.datos[attribute]
    pool = same_script(item, catalog)
    random.shuffle(pool)
    preferred = set(catalog.similar.get(item.id, ())) if recall else set()
    pool.sort(key=lambda other: other.id not in preferred)
    choices = [Choice(answer, item.id)]
    seen = {answer}
    matches = accepted_romaji(item)
    for other in pool:
        label = other.datos[attribute]
        ambiguous = prompt in accepted_romaji(other) if recall else label in matches
        if label in seen or ambiguous:
            continue
        choices.append(Choice(label, other.id))
        seen.add(label)
        if len(choices) == count:
            break
    random.shuffle(choices)
    return Question(prompt, answer, tuple(choices))


def recognize(item: Item, catalog: Catalog, random: Random, count: int) -> Question:
    return multiple_choice(item, catalog, random, count, recall=False)


def recall(item: Item, catalog: Catalog, random: Random, count: int) -> Question:
    return multiple_choice(item, catalog, random, count, recall=True)


def write(item: Item, catalog: Catalog, _random: Random, _count: int) -> Question:
    # Cada texto escrito apunta a un ID solo cuando se identifica sin ambigüedad.
    canonical: dict[str, list[str]] = {}
    variants: dict[str, list[str]] = {}
    for other in same_script(item, catalog):
        canonical.setdefault(other.datos["romaji"], []).append(other.id)
        for variant in accepted_romaji(other):
            variants.setdefault(variant, []).append(other.id)
    neighbors = {word: ids[0] for word, ids in (variants | canonical).items() if len(ids) == 1}
    return Question(item.datos["kana"], item.datos["romaji"],
                    accepted=frozenset(accepted_romaji(item)), written_neighbors=neighbors)


def evaluate_option(question: Question, answer: str | None) -> Evaluation:
    if answer is None:
        return Evaluation(False)
    for choice in question.choices:
        if answer == choice.label:
            return Evaluation(True) if answer == question.correct else Evaluation(False, choice.item_id)
    raise ValueError("Escoge una de las opciones de la pregunta.")


def evaluate_written(question: Question, answer: str | None) -> Evaluation:
    reply = normalize(answer or "")
    if reply in question.accepted:
        return Evaluation(True)
    return Evaluation(False, (question.written_neighbors or {}).get(reply))


EXERCISES = {
    "recognize": Exercise(frozenset({"kana"}), recognize, evaluate_option),
    "recall": Exercise(frozenset({"kana"}), recall, evaluate_option),
    "write": Exercise(frozenset({"kana"}), write, evaluate_written),
}

def spellings(reading: str, catalog: Catalog):
    """Construye alternativas por sílaba, sin multiplicar todas las combinaciones."""
    paths = []
    for part in reading_key(reading).split("／"):
        text = part.replace("、", "")
        tokens = []
        double = False
        vowel = ""
        while text:
            if text[0] in "っッ":
                if double:
                    raise ValueError("Revisa la consonante doble de la lectura.")
                double = True
                text = text[1:]
                continue
            if text[0] == "ー":
                if not vowel or double:
                    raise ValueError("Revisa la vocal larga de la lectura.")
                variants = {vowel}
                text = text[1:]
            else:
                glyph = text[:2] if text[:2] in catalog.by_glyph else text[0]
                item = catalog.by_glyph.get(glyph)
                if not item:
                    raise ValueError("La lectura contiene un kana no admitido.")
                text = text[len(glyph):]
                variants = accepted_romaji(item)
                if glyph in "んン":
                    variants.update(("nn", "n'"))
                if double:
                    variants = {v[0] + v for v in variants} | {"t" + v for v in variants if v.startswith("ch")}
                    double = False
            if vowel == "o" and variants & {"u", "o"}:
                variants.update(("u", "o"))
            if vowel == "e" and variants & {"i", "e"}:
                variants.update(("i", "e"))
            tokens.append(variants)
            last = sorted(variants)[0][-1]
            vowel = last if last in "aeiou" else ""
        if not tokens or double:
            raise ValueError("Completa la lectura en kana.")
        paths.append(tokens)
    return tuple(paths)


def evaluate_spelling(question, answer):
    reply = "".join(normalize(answer or "").split()).replace("’", "'")
    reply = reply.translate(str.maketrans({"ā": "aa", "ī": "ii", "ū": "uu", "ē": "ee", "ō": "oo"}))
    for tokens in question.spellings:
        positions = {0}
        for choices in tokens:
            positions = {start + len(option) for start in positions for option in choices
                         if reply.startswith(option, start)}
            if not positions:
                break
        if len(reply) in positions:
            return Evaluation(True)
    return Evaluation(False)


def word_choices(item, vocabulary, random, count, *, recall):
    """Elige primero la misma lección y luego la distancia mínima disponible."""
    if not recall and vocabulary.ambiguous(item):
        return None
    data = item.datos
    pool = list(vocabulary.by_pos[data["pos"]])
    random.shuffle(pool)
    pool.sort(key=lambda other: abs(other.datos["lesson"] - data["lesson"]))
    field = "reading" if recall else "es"
    choices = []
    meanings = set()
    readings = set()
    for other in [item, *pool]:
        meaning = normalize(other.datos["es"])
        keys = set(reading_key(other.datos["reading"]).split("／"))
        if meaning in meanings or readings & keys:
            continue
        meanings.add(meaning)
        readings.update(keys)
        choices.append(Choice(other.datos[field], other.id))
        if len(choices) == count:
            random.shuffle(choices)
            return Question(data["es" if recall else "reading"], data[field], tuple(choices))
    return None


def vocab_question(item, vocabulary, catalog, random, config, box, quiz):
    if quiz:
        exercise = "V1"
    elif box >= config.advanced_from_box:
        exercise = random.choice(("V2", "V3"))
    elif vocabulary.ambiguous(item):
        exercise = "V2"
    else:
        exercise = random.choice(("V1", "V2")) if box else "V1"
    if exercise != "V3":
        question = word_choices(item, vocabulary, random, config.options_count, recall=exercise == "V2")
        if question:
            return exercise, question
        if quiz:
            raise ValueError("Esta palabra no admite una pregunta de reconocimiento.")
    return "V3", Question(item.datos["es"], item.datos["reading"],
                          spellings=spellings(item.datos["reading"], catalog))
