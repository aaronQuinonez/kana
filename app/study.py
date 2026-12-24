"""Coordina la pantalla actual con las funciones puras y la base de datos."""

from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from itertools import chain
from random import Random
from threading import RLock
from uuid import uuid4

from .clock import Clock, study_day
from .config import Config
from .content import Catalog, GROUP_TIERS, Item, SCRIPTS
from .engine import Card, Entry, Queue, assign_box, due_cards, grade, mixed_session, place
from .exercises import (EXERCISES, Question, evaluate_option, evaluate_spelling, spellings,
                        vocab_question, word_choices)
from .vocabulary import POS, Vocabulary, load_vocabulary, public_word, validate_word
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
    inferred: int = 0          # Palabras colocadas sin preguntar al superar la prueba.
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
        self.book = load_vocabulary()
        self.vocab = Vocabulary(self.book, store.words())
        self.active: Session | None = None  # El usuario local estudia una sesión a la vez.

    def today(self) -> date:
        return study_day(self.clock.now(), self.config.day_starts_hour)

    def unlocked(self, cards: dict[str, Card], settings: dict) -> tuple[str, ...]:
        return self.catalog.unlocks(cards, self.config.unlock_percent, self.config.unlock_min_box,
                                    tuple(settings["unlocked_groups"]))

    def item(self, key):
        return self.catalog.items.get(key) or self.vocab.items[key]

    def lessons(self, cards, settings):
        return self.vocab.lesson_progress(cards, self.config, settings["unlocked_lesson"])

    def plan(self, cards: dict[str, Card], settings: dict, today: date,
             *, reviews_only: bool = False) -> tuple[str, ...]:
        pools = []
        if not reviews_only:
            unlocked = set(self.unlocked(cards, settings))
            kana = (item.id for item in self.catalog.items.values()
                    if f'{item.datos["script"]}:{item.datos["group"]}' in unlocked)
            available = {row["lesson"] for row in self.lessons(cards, settings) if row["unlocked"]}
            words = (item.id for item in chain(self.vocab.lessons.get(0, ()), self.book.values())
                     if not item.datos["lesson"] or item.datos["lesson"] in available)
            pools = [(kana, max(0, settings["new_per_day"] - self.store.new_today(today, "kana"))),
                     (words, max(0, settings["new_per_day_vocab"] - self.store.new_today(today, "vocab")))]
        return mixed_session(cards.values(), pools, today, settings["session_size"])

    def vocabulary(self, lesson=None):
        with self.lock:
            settings = self.store.settings()
            cards = self.store.cards()
            notes = self.store.notes()
            rows = [public_word(item) | {"note": notes.get(item.id, ""), "box": cards.get(item.id, Card(item.id)).box}
                    for item in self.vocab.lessons.get(lesson, ())]
            return {"lessons": self.lessons(cards, settings), "words": rows, "pos": POS,
                    "suggest": not settings["vocab_visited"], "quiz_size": self.config.quiz_size,
                    "quiz_pass": self.config.quiz_pass, "quiz_slow_box": self.config.quiz_slow_box,
                    "min_box": self.config.unlock_min_box}

    def mark_visited(self):
        with self.lock:
            self.store.set_values({"vocab_visited": True})

    def save_word(self, key, fields, note):
        with self.lock:
            if key is not None and key not in self.vocab.items:
                raise ValueError("Palabra desconocida.")
            if fields is None:
                if not key:
                    raise ValueError("Falta la palabra.")
                self.store.save_word(key, note)
                return {"id": key}
            if key and key in self.book:
                raise ValueError("Solo puedes editar la nota de esta palabra.")
            previous = self.vocab.items.get(key)
            key = key or "u-" + uuid4().hex
            word = {name: value.strip() for name, value in fields.items()}
            word["jp"] = word["jp"] or (previous.datos["jp"] if previous else word["reading"])
            validate_word(dict(word, item_id=key))
            spellings(word["reading"], self.catalog)
            self.store.save_word(key, note, word)
            self.reload_words()
            return {"id": key}

    def reload_words(self):
        self.vocab = Vocabulary(self.book, self.store.words())
        self.active = None

    def delete_word(self, key):
        with self.lock:
            if key not in self.vocab.items or key in self.book:
                raise ValueError("Elige una palabra propia.")
            self.store.delete_word(key)
            self.reload_words()

    def stuck(self, cards, settings):
        return sorted((card for card in cards.values() if card.lapses >= settings["stuck_threshold"]),
                      key=lambda card: -card.lapses)

    def describe(self, key):
        item = self.item(key)
        if item.tipo == "kana":
            return {"kana": item.datos["kana"], "romaji": item.datos["romaji"]}
        return {"word": public_word(item)}

    def reveal(self, key):
        result = self.describe(key)
        if "word" in result:
            result["word"]["note"] = self.store.notes().get(key, "")
        return result

    def home(self) -> dict:
        with self.lock:
            today = self.today()
            cards = self.store.cards()
            settings = self.store.settings()
            planned = self.plan(cards, settings, today)
            new = sum(cards.get(item_id, Card(item_id)).new for item_id in planned)
            new_words = sum(key in self.vocab.items and cards.get(key, Card(key)).new for key in planned)
            due = len(due_cards(cards.values(), today))
            return {
                "day": today.isoformat(), "new": new, "new_vocab": new_words, "reviews": len(planned) - new,
                "due": due, "streak": streak_days(self.store.activity_days(), today),
                "backlog": due > settings["session_size"] * self.config.backlog_multiplier,
                "placement_done": settings["placement_done"], "placement_seen": len(self.store.placement_seen()),
                "placement_total": sum(item.datos["group"] == "base" for item in self.catalog.items.values()),
            }

    def progress(self) -> dict:
        with self.lock:
            cards = self.store.cards()
            settings = self.store.settings()
            failures = self.store.failure_counts(self.config.top_failures, "vocab")
            mastered = sum(key in self.vocab.items and card.box == self.config.mastered_box
                           for key, card in cards.items())
            rows = [
                {"id": item.id, **item.datos, "box": cards.get(item.id, Card(item.id)).box}
                for item in self.catalog.items.values()
            ]
            return {
                "cards": rows, "unlocked": self.unlocked(cards, settings),
                "lessons": self.lessons(cards, settings), "min_box": self.config.unlock_min_box,
                "vocab_total": len(self.vocab.items), "vocab_mastered": mastered,
                "word_failures": [self.describe(row["item_id"]) | {"count": row["count"]} for row in failures],
                "stuck": [self.describe(card.item_id) | {"count": card.lapses}
                          for card in self.stuck(cards, settings)],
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
            "new_per_day_vocab": values["new_per_day_vocab"], "stuck_threshold": values["stuck_threshold"],
            "new_max": self.config.new_per_day_max, "session_max": self.config.session_size_max,
            "day_starts_hour": self.config.day_starts_hour, "backup_days": self.config.backup_interval_days,
            "backup_keep": self.config.backup_keep,
        }

    def update_preferences(self, new_per_day: int, session_size: int, new_per_day_vocab=None, stuck_threshold=None) -> dict:
        with self.lock:
            if not 0 <= new_per_day <= self.config.new_per_day_max or not 1 <= session_size <= self.config.session_size_max:
                raise ValueError("Los ajustes están fuera de los límites permitidos.")
            changes = {"new_per_day": new_per_day, "session_size": session_size}
            if new_per_day_vocab is not None:
                if not 0 <= new_per_day_vocab <= self.config.new_per_day_max:
                    raise ValueError("Cupo de vocabulario inválido.")
                changes["new_per_day_vocab"] = new_per_day_vocab
            if stuck_threshold is not None:
                if stuck_threshold < 1:
                    raise ValueError("El umbral debe ser positivo.")
                changes["stuck_threshold"] = stuck_threshold
            self.store.set_values(changes)
            return self.preferences()

    def skip_placement(self):
        with self.lock:
            if self.active and self.active.mode == "placement":
                self.active = None
            self.store.set_values({"placement_done": True})

    def choose_items(self, mode: str, scripts: tuple[str, ...], groups: tuple[str, ...],
                     cards: dict[str, Card], settings: dict, kind="kana", lessons=(), stuck=False) -> tuple[str, ...]:
        if mode == "quiz":
            if len(lessons) != 1 or not lessons[0] or lessons[0] not in self.vocab.lessons:
                raise ValueError("Elige una lección del libro.")
            candidates = list(self.vocab.lessons[lessons[0]])
            self.random.shuffle(candidates)
            ids = []
            for item in candidates:
                if word_choices(item, self.vocab, self.random, self.config.options_count, recall=False):
                    ids.append(item.id)
                if len(ids) == self.config.quiz_size:
                    return tuple(ids)
            raise ValueError("Faltan palabras con una lectura inequívoca para esta prueba.")
        if mode == "stuck":
            return tuple(card.item_id for card in self.stuck(cards, settings)[:settings["session_size"]])
        if mode == "practice" and kind == "vocab":
            if not lessons or any(number not in self.vocab.lessons and number != 0 for number in lessons):
                raise ValueError("Selecciona al menos una lección.")
            ids = [item.id for item in self.vocab.items.values() if item.datos["lesson"] in lessons]
            return self.practice_ids(ids, cards, settings, stuck)
        if mode == "practice" and kind != "kana":
            raise ValueError("Tipo de práctica inválido.")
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
        return self.practice_ids(ids, cards, settings, stuck)

    def practice_ids(self, ids, cards, settings, stuck):
        if stuck:
            stuck_ids = {card.item_id for card in self.stuck(cards, settings)}
            ids = [key for key in ids if key in stuck_ids]
        self.random.shuffle(ids)
        return tuple(ids[:settings["session_size"]])

    def start(self, mode: str, scripts=(), groups=(), kind="kana", lessons=(), stuck=False) -> dict:
        with self.lock:
            cards = self.store.cards()
            ids = self.choose_items(mode, scripts, groups, cards, self.store.settings(), kind, lessons, stuck)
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
        item = self.item(entry.item_id)
        card = cards.get(item.id, Card(item.id))
        if item.tipo == "vocab":
            exercise_id, question = vocab_question(item, self.vocab, self.catalog, self.random,
                                                   self.config, card.box, session.mode == "quiz")
        else:
            if session.mode == "placement":
                exercise_id = "write"
            elif card.box == 0:
                exercise_id = "recognize"
            elif card.box < self.config.advanced_from_box:
                exercise_id = self.random.choice(("recognize", "recall"))
            else:
                exercise_id = self.random.choice(("recall", "write"))
            question = EXERCISES[exercise_id].ask(item, self.catalog, self.random, self.config.options_count)
        intro = card.new and session.mode not in ("placement", "quiz")
        started = None if intro else self.clock.timer()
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
            return base | {"stage": "intro"} | self.reveal(turn.item.id)
        return base | {
            "stage": "question", "exercise": turn.exercise, "prompt": turn.question.prompt,
            "script": turn.item.datos.get("script"), "options": [choice.label for choice in turn.question.choices],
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
            if turn.item.tipo == "vocab":
                evaluate = evaluate_spelling if turn.exercise == "V3" else evaluate_option
            else:
                evaluate = EXERCISES[turn.exercise].evaluate
            evaluation = evaluate(turn.question, response)
            now = self.clock.now()
            elapsed_ms = max(0, round((self.clock.timer() - turn.started) * 1000))
            cards = self.store.cards()
            settings = self.store.settings()
            item_id = turn.item.id
            card = cards.get(item_id, Card(item_id))
            placement = session.mode == "placement"
            quiz = session.mode == "quiz"
            inferred = ()
            is_word = turn.item.tipo == "vocab"
            if quiz:
                updated, inferred = self.quiz_result(session, card, cards, evaluation.correct, elapsed_ms, now)
                queue = session.queue.answered(turn.entry, True, gap=0)
            elif placement:
                updated = place(card, evaluation.correct, elapsed_ms, now, self.config)
                queue = session.queue.answered(turn.entry, True, gap=0)
            else:
                updated = grade(card, evaluation.correct, elapsed_ms, now, self.config, retry=turn.entry.retry,
                                fast_ms=self.config.vocab_fast_ms if is_word else self.config.fast_ms)
                gap = self.random.randint(*self.config.retry_gap)
                queue = session.queue.answered(turn.entry, evaluation.correct, gap)
            introduced = card.new and not (placement or quiz)
            # La escritura se completa antes de avanzar la cola en memoria.
            cards[item_id] = updated
            cards.update((other.item_id, other) for other in inferred)
            unlocks = list(self.unlocked(cards, settings))
            values = {"unlocked_groups": unlocks}
            if is_word:
                values["unlocked_lesson"] = max(row["lesson"] for row in self.lessons(cards, settings)
                                                if row["unlocked"])
            if placement and not queue.remaining:
                values["placement_done"] = True
            review = Review(item_id, now, study_day(now, self.config.day_starts_hour),
                            session.mode if placement or quiz else turn.exercise, evaluation.correct,
                            elapsed_ms, response, introduced)
            self.store.record(updated, review, answered_id=None if is_word else evaluation.answered_id,
                              values=values, item_type=turn.item.tipo, inferred=inferred)
            session.inferred += len(inferred)

            session.queue = queue
            session.seen.add(item_id)
            session.introduced += int(introduced)
            session.correct += int(evaluation.correct)
            if not evaluation.correct:
                session.mistakes[item_id] += 1
            turn.result = self.page_info(session) | {
                "stage": "feedback", "retry": turn.entry.retry, "correct": evaluation.correct,
                **self.reveal(item_id),
                "box": updated.box, "response_ms": elapsed_ms, "is_last": not queue.remaining,
            }
            return turn.result

    def quiz_result(self, session, card, cards, correct, elapsed_ms, now):
        config = self.config
        if correct:
            box = config.quiz_fast_box if elapsed_ms <= config.vocab_fast_ms else config.quiz_slow_box
            updated = assign_box(card, box, now, config)
        else:
            updated = replace(card, box=0, due_date=None, streak=0, lapses=card.lapses + 1, last_seen=now)
        inferred = []
        if not session.queue.remaining and session.correct + int(correct) >= config.quiz_pass:
            lesson = self.vocab.items[card.item_id].datos["lesson"]
            for word in self.vocab.lessons[lesson]:
                other = cards.get(word.id, Card(word.id))
                if word.id != card.item_id and word.id not in session.seen and other.new:
                    inferred.append(assign_box(other, config.quiz_slow_box, now, config))
        return updated, tuple(inferred)

    def finish(self, session_id: str) -> dict:
        with self.lock:
            session = self.get_session(session_id)
            session.finished = True
            session.turn = None
            return self.summary(session)

    def summary(self, session: Session) -> dict:
        mistakes = [self.describe(item_id) | {"count": count}
                    for item_id, count in session.mistakes.most_common(self.config.top_failures)]
        return self.page_info(session) | {
            "stage": "summary", "correct": session.correct, "attempts": session.queue.attempts,
            "new": session.introduced, "mistakes": mistakes, "inferred": session.inferred,
            "quiz_slow_box": self.config.quiz_slow_box,
        }

    def restore(self, snapshot: dict):
        with self.lock:
            if isinstance(snapshot, dict) and isinstance(snapshot.get("words"), list):
                for word in snapshot["words"]:
                    if isinstance(word, dict) and isinstance(word.get("reading"), str):
                        spellings(word["reading"], self.catalog)
            self.store.restore(snapshot, set(self.catalog.items), set(self.book))
            self.reload_words()

    def reset(self):
        with self.lock:
            self.store.reset()
            self.reload_words()

    def backup(self):
        with self.lock:
            return self.store.backup_if_due(self.clock.now())
