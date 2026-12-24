"""Lee los ítems de kana y calcula qué grupos están disponibles."""

from dataclasses import dataclass
import json
from pathlib import Path

from .config import ROOT
from .engine import Card

# Cada tupla es un peldaño. Todos sus grupos deben alcanzar el umbral.
GROUP_TIERS = (
    ("base",), ("dakuten", "handakuten"), ("yoon",), ("yoon-voiced", "extended"),
)
SCRIPTS = ("hiragana", "katakana")


@dataclass(frozen=True)
class Item:
    id: str                   # Identificador estable de un ítem en la base de datos.
    tipo: str                 # Tipo de ítem al que un ejercicio puede apuntar.
    datos: dict[str, str | int]     # Texto del ítem, como la grafía y el silabario.


@dataclass(frozen=True)
class Catalog:
    items: dict[str, Item]             # Índice para buscar una ficha por identificador.
    by_glyph: dict[str, Item]          # Índice para buscar una ficha por su grafía.
    similar: dict[str, tuple[str, ...]]  # Candidatos a distractores, por identificador.

    def unlocks(self, cards: dict[str, Card], percent: int, min_box: int,
                earned: tuple[str, ...] = ()) -> tuple[str, ...]:
        """Añade los grupos que la persona ya puede empezar a estudiar."""
        unlocked = set(earned)
        for script in SCRIPTS:
            # ready indica si se alcanzó el umbral del peldaño anterior.
            ready = True
            for tier in GROUP_TIERS:
                ready_groups = []
                for group in tier:
                    members = [item.id for item in self.items.values()
                               if item.datos["script"] == script and item.datos["group"] == group]
                    if not members:
                        continue
                    key = f"{script}:{group}"
                    if ready or key in unlocked:
                        unlocked.add(key)
                    passed = sum(member in cards and cards[member].box >= min_box for member in members)
                    ready_groups.append(key in unlocked and passed * 100 >= percent * len(members))
                ready = all(ready_groups)
        return tuple(sorted(unlocked))


def load_catalog(folder: Path = ROOT / "content") -> Catalog:
    """Carga las dos tablas autorizadas. Los IDs usan los puntos de código."""
    kana = json.loads((folder / "kana.json").read_text(encoding="utf-8"))
    similar = json.loads((folder / "kana-confusables.json").read_text(encoding="utf-8"))
    items = {}
    by_glyph = {}
    for script, groups in kana.items():
        for rows in groups.values():
            for row in rows:
                glyph = row["kana"]
                code = "-".join(f"{ord(char):04x}" for char in glyph)
                item_id = f"kana-{script}-{code}"
                if glyph in by_glyph:
                    raise ValueError(f"Grafía repetida en kana.json ({item_id}).")
                item = Item(item_id, "kana", {**row, "script": script})
                items[item_id] = item
                by_glyph[glyph] = item

    neighbors: dict[str, dict[str, None]] = {}
    for group in similar:
        ids = [by_glyph[glyph].id for glyph in group]
        for item_id in ids:
            neighbors.setdefault(item_id, {}).update(dict.fromkeys(other for other in ids if other != item_id))
    return Catalog(items, by_glyph, {key: tuple(ids) for key, ids in neighbors.items()})
