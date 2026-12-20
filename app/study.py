"""Coordina la pantalla actual con las funciones puras y la base de datos."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from random import Random
from threading import RLock
from uuid import uuid4

from .clock import Clock, study_day
from .config import Config
from .content import Catalog, GROUP_TIERS, Item, SCRIPTS
from .engine import Card, Entry, Queue, build_session, due_cards, grade, place
from .exercises import EXERCISES, Question
from .store import Review, Store


class SessionExpired(Exception):
    """Una pantalla pertenece a una sesión que ya no está activa."""


@dataclass
class Turn:
    entry: Entry                 # Tarjeta extraída de la cola de la sesión actual.
    item: Item                   # Datos que usa el ejercicio para esta tarjeta.
    token: str                   # Clave única para identificar este intento.
    exercise: str                # Clave del ejercicio escogido en el registro.
    question: Question           # Pregunta y solución que guarda el servidor.
    started: float | None        # Lectura del cronómetro al mostrar la pregunta.
    result: dict | None = None   # Respuesta guardada para reintentos de la petición.


@dataclass
class Session:
    id: str                      # Identificador único de esta sesión.
    mode: str                    # Cómo se eligieron las tarjetas.
    queue: Queue                 # Tarjetas pendientes y correcciones programadas.
    total: int                   # Número de tarjetas originales seleccionadas.
    turn: Turn | None = None     # Pantalla que se está mostrando ahora mismo.
    seen: set[str] = field(default_factory=set)        # IDs ya respondidos en la sesión.
    mistakes: Counter = field(default_factory=Counter)  # Fallos por ID, incluso después de repetir.
    correct: int = 0             # Número de aciertos entre todos los intentos.
    introduced: int = 0          # Tarjetas nuevas efectivamente estudiadas.
    finished: bool = False       # Si ya se mostró el resumen final.


def streak_days(days: set[date], today: date) -> int:
    """Cuenta días seguidos de práctica hasta hoy o hasta ayer."""
    cursor = today if today in days else today - timedelta(days=1)
    count = 0
    while cursor in days:
        count += 1
        cursor -= timedelta(days=1)
    return count


class Study:
    def __init__(self, catalog: Catalog, store: Store, config: Config, clock: Clock,
                 random: Random | None = None):
        self.catalog = catalog             # Datos y grupos de kana.
        self.store = store                 # Fichas guardadas, historial y ajustes.
        self.config = config               # Números editables de los ejercicios.
        self.clock = clock                 # Hora inyectable de la aplicación.
        self.random = random or Random()   # Fuente de orden y distractores.
        self.lock = RLock()                # Evita que dos pestañas califiquen a la vez.
        self.active: Session | None = None  # El usuario local estudia una sesión a la vez.

    def today(self) -> date:
        return study_day(self.clock.now(), self.config.day_starts_hour)

    def unlocked(self, cards: dict[str, Card], settings: dict) -> tuple[str, ...]:
        return self.catalog.unlocks(cards, self.config.unlock_percent, self.config.unlock_min_box,
                                    tuple(settings["unlocked_groups"]))

    def plan(self, cards: dict[str, Card], settings: dict, today: date,
             *, reviews_only: bool = False) -> tuple[str, ...]:
        unlocked = set(self.unlocked(cards, settings))
        eligible = (item.id for item in self.catalog.items.values()
                    if f'{item.datos["script"]}:{item.datos["group"]}' in unlocked)
        new_limit = 0 if reviews_only else max(0, settings["new_per_day"] - self.store.new_today(today))
        return build_session(cards.values(), eligible, today, limit=settings["session_size"], new_limit=new_limit)

    def home(self) -> dict:
        with self.lock:
            today = self.today()
            cards = self.store.cards()
            settings = self.store.settings()
            planned = self.plan(cards, settings, today)
            new = sum(cards.get(item_id, Card(item_id)).new for item_id in planned)
            due = len(due_cards(cards.values(), today))
            return {
                "day": today.isoformat(), "new": new, "reviews": len(planned) - new,
                "due": due, "streak": streak_days(self.store.activity_days(), today),
                "backlog": due > settings["session_size"] * self.config.backlog_multiplier,
                "placement_done": settings["placement_done"], "placement_seen": len(self.store.placement_seen()),
                "placement_total": sum(item.datos["group"] == "base" for item in self.catalog.items.values()),
            }

    def progress(self) -> dict:
        with self.lock:
            cards = self.store.cards()
            rows = [
                {"id": item.id, **item.datos, "box": cards.get(item.id, Card(item.id)).box}
                for item in self.catalog.items.values()
            ]
            return {
                "cards": rows, "unlocked": self.unlocked(cards, self.store.settings()),
                "streak": streak_days(self.store.activity_days(), self.today()),
                "intervals": self.config.intervals_days, "mastered_box": self.config.mastered_box,
                "failures": self.store.failure_counts(self.config.top_failures),
                "top_failures": self.config.top_failures,
                "confusions": self.store.confusions(),
            }

    def preferences(self) -> dict:
        values = self.store.settings()
        return {
            "new_per_day": values["new_per_day"], "session_size": values["session_size"],
            "new_max": self.config.new_per_day_max, "session_max": self.config.session_size_max,
            "day_starts_hour": self.config.day_starts_hour, "backup_days": self.config.backup_interval_days,
            "backup_keep": self.config.backup_keep,
        }

    def update_preferences(self, new_per_day: int, session_size: int) -> dict:
        with self.lock:
            if not 0 <= new_per_day <= self.config.new_per_day_max or not 1 <= session_size <= self.config.session_size_max:
                raise ValueError("Los ajustes están fuera de los límites permitidos.")
            self.store.set_values({"new_per_day": new_per_day, "session_size": session_size})
            return self.preferences()

    def skip_placement(self):
        with self.lock:
            if self.active and self.active.mode == "placement":
                self.active = None
            self.store.set_values({"placement_done": True})

    def choose_items(self, mode: str, scripts: tuple[str, ...], groups: tuple[str, ...],
                     cards: dict[str, Card], settings: dict) -> tuple[str, ...]:
        if mode in ("today", "reviews"):
            return self.plan(cards, settings, self.today(), reviews_only=mode == "reviews")
        if mode == "placement":
            if settings["placement_done"]:
                raise ValueError("La prueba de nivel ya se cerró.")
            seen = self.store.placement_seen()
            ids = [item.id for item in self.catalog.items.values()
                   if item.datos["group"] == "base" and item.id not in seen]
            self.random.shuffle(ids)
            return tuple(ids)
        if mode == "similar":
            pairs = self.store.confusions()
            ids = tuple(dict.fromkeys(row[key] for row in pairs for key in ("shown_id", "answered_id")))
            return ids[:settings["session_size"]]
        available = {group for tier in GROUP_TIERS for group in tier}
        if mode != "practice" or not set(scripts) <= set(SCRIPTS) or not set(groups) <= available:
            raise ValueError("Selecciona un modo, silabario y grupo válidos.")
        if not scripts or not groups:
            raise ValueError("Elige al menos un silabario y un grupo.")
        ids = [item.id for item in self.catalog.items.values()
               if item.datos["script"] in scripts and item.datos["group"] in groups]
        self.random.shuffle(ids)
        return tuple(ids[:settings["session_size"]])

    def start(self, mode: str, scripts: tuple[str, ...], groups: tuple[str, ...]) -> dict:
        with self.lock:
            cards = self.store.cards()
            ids = self.choose_items(mode, scripts, groups, cards, self.store.settings())
            session = Session(uuid4().hex, mode, Queue(ids), len(ids))
            self.active = session
            return self.draw(session, cards)

    def get_session(self, session_id: str) -> Session:
        if not self.active or self.active.id != session_id:
            raise SessionExpired("Esta sesión ya se cerró. Vuelve a Inicio.")
        return self.active

    def current(self) -> dict | None:
        with self.lock:
            return self.page(self.active) if self.active and not self.active.finished else None

    def draw(self, session: Session, cards: dict[str, Card]) -> dict:
        entry, queue = session.queue.draw()
        if not entry:
            session.finished = True
            session.turn = None
            if session.mode == "placement":
                self.store.set_values({"placement_done": True})
            return self.summary(session)
        item = self.catalog.items[entry.item_id]
        card = cards.get(item.id, Card(item.id))
        if session.mode == "placement":
            exercise_id = "write"
        elif card.box == 0:
            exercise_id = "recognize"
        elif card.box < self.config.advanced_from_box:
            exercise_id = self.random.choice(("recognize", "recall"))
        else:
            exercise_id = self.random.choice(("recall", "write"))
        exercise = EXERCISES[exercise_id]
        if item.tipo not in exercise.types:
            raise ValueError("El ejercicio no acepta este tipo de ítem.")
        question = exercise.ask(item, self.catalog, self.random, self.config.options_count)
        started = None if card.new and session.mode != "placement" else self.clock.timer()
        session.queue = queue
        session.turn = Turn(entry, item, uuid4().hex, exercise_id, question, started)
        return self.page(session)

    def page(self, session: Session) -> dict:
        if session.finished or session.turn is None:
            return self.summary(session)
        turn = session.turn
        if turn.result is not None:
            return turn.result
        base = self.page_info(session) | {"token": turn.token, "retry": turn.entry.retry}
        if turn.started is None:
            return base | {"stage": "intro", "kana": turn.item.datos["kana"], "romaji": turn.item.datos["romaji"]}
        return base | {
            "stage": "question", "exercise": turn.exercise, "prompt": turn.question.prompt,
            "script": turn.item.datos["script"], "options": [choice.label for choice in turn.question.choices],
        }

    def page_info(self, session: Session) -> dict:
        return {"session": session.id, "mode": session.mode, "total": session.total, "done": len(session.seen)}

    def present(self, session_id: str) -> dict:
        with self.lock:
            session = self.get_session(session_id)
            if session.turn and session.turn.started is None and not session.finished:
                session.turn.started = self.clock.timer()
            return self.page(session)

    def next_page(self, session_id: str) -> dict:
        with self.lock:
            session = self.get_session(session_id)
            if session.finished or not session.turn or session.turn.result is None:
                return self.page(session)
            return self.draw(session, self.store.cards())

    def answer(self, session_id: str, token: str, response: str | None) -> dict:
        with self.lock:
            session = self.get_session(session_id)
            turn = session.turn
            if session.finished or turn is None or turn.started is None or turn.token != token:
                raise SessionExpired("La pregunta ya no está activa.")
            if turn.result is not None:
                return turn.result
            evaluation = EXERCISES[turn.exercise].evaluate(turn.question, response)
            now = self.clock.now()
            elapsed_ms = max(0, round((self.clock.timer() - turn.started) * 1000))
            cards = self.store.cards()
            settings = self.store.settings()
            item_id = turn.item.id
            card = cards.get(item_id, Card(item_id))
            placement = session.mode == "placement"
            if placement:
                updated = place(card, evaluation.correct, elapsed_ms, now, self.config)
                queue = session.queue.answered(turn.entry, True, gap=0)
            else:
                updated = grade(card, evaluation.correct, elapsed_ms, now, self.config, retry=turn.entry.retry)
                gap = self.random.randint(*self.config.retry_gap)
                queue = session.queue.answered(turn.entry, evaluation.correct, gap)
            introduced = card.new and not placement
            # La escritura se completa antes de avanzar la cola en memoria.
            cards[item_id] = updated
            unlocks = list(self.unlocked(cards, settings))
            values = {"unlocked_groups": unlocks}
            if placement and not queue.remaining:
                values["placement_done"] = True
            review = Review(item_id, now, study_day(now, self.config.day_starts_hour),
                            "placement" if placement else turn.exercise, evaluation.correct,
                            elapsed_ms, response, introduced)
            self.store.record(updated, review, answered_id=evaluation.answered_id, values=values)

            session.queue = queue
            session.seen.add(item_id)
            session.introduced += int(introduced)
            session.correct += int(evaluation.correct)
            if not evaluation.correct:
                session.mistakes[item_id] += 1
            turn.result = self.page_info(session) | {
                "stage": "feedback", "retry": turn.entry.retry, "correct": evaluation.correct,
                "kana": turn.item.datos["kana"], "romaji": turn.item.datos["romaji"],
                "box": updated.box, "response_ms": elapsed_ms, "is_last": not queue.remaining,
            }
            return turn.result

    def finish(self, session_id: str) -> dict:
        with self.lock:
            session = self.get_session(session_id)
            session.finished = True
            session.turn = None
            return self.summary(session)

    def summary(self, session: Session) -> dict:
        mistakes = [{"kana": self.catalog.items[item_id].datos["kana"],
                     "romaji": self.catalog.items[item_id].datos["romaji"], "count": count}
                    for item_id, count in session.mistakes.most_common(self.config.top_failures)]
        return self.page_info(session) | {
            "stage": "summary", "correct": session.correct, "attempts": session.queue.attempts,
            "new": session.introduced, "mistakes": mistakes,
        }

    def restore(self, snapshot: dict):
        with self.lock:
            self.store.restore(snapshot, set(self.catalog.items))
            self.active = None

    def reset(self):
        with self.lock:
            self.store.reset()
            self.active = None

    def backup(self):
        with self.lock:
            return self.store.backup_if_due(self.clock.now())
