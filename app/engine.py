"""Reglas puras del archivero. Las tarjetas se identifican por texto opaco."""

from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from itertools import islice, zip_longest
from typing import Iterable

from .clock import study_day
from .config import Config


@dataclass(frozen=True)
class Card:
    item_id: str                           # Etiqueta permanente de la ficha.
    box: int = 0                           # Número de cajón del archivero.
    due_date: date | None = None           # Día local a partir del cual se repasa.
    streak: int = 0                        # Aciertos seguidos en repasos programados.
    lapses: int = 0                        # Errores cometidos mientras se estudia.
    first_seen: datetime | None = None    # Fecha y hora de la primera presentación evaluada.
    last_seen: datetime | None = None     # Fecha y hora de la última evaluación.

    @property
    def new(self) -> bool:
        """Una ficha sin fecha de repaso y en el cajón inicial aún se puede introducir."""
        return self.box == 0 and self.due_date is None


def grade(card: Card, correct: bool, elapsed_ms: int, now: datetime, config: Config,
          *, retry: bool = False, fast_ms: int | None = None) -> Card:
    """Mueve la tarjeta y agenda su siguiente repaso, usando la hora recibida."""
    if retry:
        # El reintento es práctico. La primera respuesta ya agendó el día siguiente.
        return replace(card, last_seen=now, lapses=card.lapses + int(not correct))

    box = card.box
    if not correct:
        box = config.failure_box
    elif elapsed_ms <= (config.fast_ms if fast_ms is None else fast_ms):
        box = min(box + 1, config.mastered_box)
    # Un acierto lento en el cajón 0 ya fue presentado y vuelve como repaso.
    days = config.intervals_days[box] if box else config.new_retry_days
    return replace(
        card, box=box, due_date=study_day(now, config.day_starts_hour) + timedelta(days=days),
        streak=card.streak + 1 if correct else 0, lapses=card.lapses + int(not correct),
        first_seen=card.first_seen or now, last_seen=now,
    )


def assign_box(card: Card, box: int, now: datetime, config: Config) -> Card:
    """Agenda una colocación sin simular un repaso."""
    day = study_day(now, config.day_starts_hour)
    return replace(card, box=box, last_seen=now, first_seen=card.first_seen or now,
                   due_date=day + timedelta(days=config.intervals_days[box]))


def place(card: Card, correct: bool, elapsed_ms: int, now: datetime, config: Config) -> Card:
    """Coloca una tarjeta según una respuesta de la prueba de nivel."""
    if not correct:
        return replace(card, last_seen=now)
    box = config.placement_fast_box if elapsed_ms <= config.placement_fast_ms else config.placement_slow_box
    return assign_box(card, box, now, config)


def due_cards(cards: Iterable[Card], today: date) -> tuple[Card, ...]:
    """Prioriza la fecha más antigua y, en empate, los fallos programados."""
    unique = {card.item_id: card for card in cards}
    return tuple(sorted(
        (card for card in unique.values() if card.due_date and card.due_date <= today),
        key=lambda card: (card.due_date, not (card.lapses and card.streak == 0), card.item_id),
    ))


def mixed_session(cards: Iterable[Card], pools: Iterable[tuple[Iterable[str], int]],
                  today: date, limit: int) -> tuple[str, ...]:
    """Sirve los vencimientos antes de alternar listas con cupos independientes."""
    known = {card.item_id: card for card in cards}
    reviews = [card.item_id for card in due_cards(known.values(), today)[:limit]]

    def fresh(ids):
        for key in dict.fromkeys(ids):
            if key not in known or known[key].new:
                yield key

    streams = [islice(fresh(ids), quota) for ids, quota in pools]
    alternating = (key for row in zip_longest(*streams) for key in row if key is not None)
    return (*reviews, *islice(alternating, limit - len(reviews)))


def build_session(cards: Iterable[Card], eligible: Iterable[str], today: date,
                  *, limit: int, new_limit: int) -> tuple[str, ...]:
    """Reserva algunas plazas para novedades y ordena los repasos por vencimiento."""
    by_id = {card.item_id: card for card in cards}  # Diccionario de fichas conocidas.
    reviews = due_cards(by_id.values(), today)
    available = (item_id for item_id in dict.fromkeys(eligible) if by_id.get(item_id, Card(item_id)).new)
    new_slots = min(new_limit, limit - int(bool(reviews)))
    new_ids = tuple(item_id for _, item_id in zip(range(new_slots), available))
    review_ids = tuple(card.item_id for card in reviews[:limit - len(new_ids)])
    return review_ids + new_ids


@dataclass(frozen=True)
class Entry:
    item_id: str           # Texto que identifica qué ficha debe salir.
    retry: bool = False    # Marca un reintento que no cambia de cajón.


@dataclass(frozen=True)
class Retry:
    item_id: str           # Ficha pendiente después de un error.
    after: int             # Respuestas que deben haberse completado antes de mostrarla.


@dataclass(frozen=True)
class Queue:
    pending: tuple[str, ...]     # Fichas originales todavía sin presentar.
    retries: tuple[Retry, ...] = ()  # Fichas falladas esperando volver a salir.
    attempts: int = 0            # Respuestas registradas en esta sesión.

    @property
    def remaining(self) -> int:
        return len(self.pending) + len(self.retries)

    def draw(self) -> tuple[Entry | None, "Queue"]:
        """Saca un reintento listo o la siguiente ficha original."""
        if self.retries and (self.retries[0].after <= self.attempts or not self.pending):
            # Si quedan pocos ejercicios, repetir al final es la única forma de corregirlos.
            return Entry(self.retries[0].item_id, True), replace(self, retries=self.retries[1:])
        if self.pending:
            return Entry(self.pending[0]), replace(self, pending=self.pending[1:])
        return None, self

    def answered(self, entry: Entry, correct: bool, gap: int) -> "Queue":
        """Cuenta la respuesta y agenda otro intento cuando hizo falta."""
        attempts = self.attempts + 1
        retries = self.retries
        if not correct:
            after = attempts + gap
            if retries:
                # El último fallo reservó su turno con el mismo tope, al menos una respuesta antes.
                after = max(after, retries[-1].after + 1)
            retries = (*retries, Retry(entry.item_id, after))
        return replace(self, retries=retries, attempts=attempts)
