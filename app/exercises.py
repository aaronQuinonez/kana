"""Registro de ejercicios y evaluación de respuestas."""

from dataclasses import dataclass
from random import Random
import unicodedata
from typing import Callable

from .content import Catalog, Item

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
