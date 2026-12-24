"""Persistencia SQLite. Cada evaluación se guarda en una sola transacción."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date, datetime
import json
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from .clock import study_day
from .config import Config
from .engine import Card
from .vocabulary import validate_word

SCHEMA_VERSION = 2   # Número de versión para migrar la base de datos en fases futuras.
BACKUP_FORMAT = "progreso-%Y-%m-%d_%H%M%S_%f"

# Las columnas se usan también en el formato portátil de las copias JSON.
COLUMNS = {
    "items_state": ("item_id", "box", "due_date", "streak", "lapses", "first_seen", "last_seen", "item_type"),
    "words": ("item_id", "jp", "reading", "es", "pos"),
    "notes": ("item_id", "note"),
    "review_log": ("id", "item_id", "ts", "study_date", "exercise", "correct", "response_ms", "answer", "introduced"),
    "confusions": ("shown_id", "answered_id", "count", "last_ts"),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS items_state (
    item_id TEXT PRIMARY KEY NOT NULL,
    box INTEGER NOT NULL CHECK (box BETWEEN 0 AND 5),
    due_date TEXT,
    streak INTEGER NOT NULL CHECK (streak >= 0),
    lapses INTEGER NOT NULL CHECK (lapses >= 0),
    first_seen TEXT,
    last_seen TEXT,
    item_type TEXT NOT NULL DEFAULT 'kana' CHECK (item_type IN ('kana','vocab'))
);
CREATE TABLE IF NOT EXISTS words (
    item_id TEXT PRIMARY KEY NOT NULL, jp TEXT NOT NULL, reading TEXT NOT NULL,
    es TEXT NOT NULL, pos TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (item_id TEXT PRIMARY KEY NOT NULL, note TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_log (
    id INTEGER PRIMARY KEY,
    item_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    study_date TEXT NOT NULL,
    exercise TEXT NOT NULL,
    correct INTEGER NOT NULL CHECK (correct IN (0, 1)),
    response_ms INTEGER NOT NULL CHECK (response_ms >= 0),
    answer TEXT,
    introduced INTEGER NOT NULL CHECK (introduced IN (0, 1))
);
CREATE TABLE IF NOT EXISTS confusions (
    shown_id TEXT NOT NULL,
    answered_id TEXT NOT NULL CHECK (answered_id <> shown_id),
    count INTEGER NOT NULL CHECK (count > 0),
    last_ts TEXT NOT NULL,
    PRIMARY KEY (shown_id, answered_id)
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY NOT NULL,
    value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS review_day ON review_log (study_date, introduced);
"""


@dataclass(frozen=True)
class Review:
    item_id: str        # Tarjeta en el centro de la pantalla.
    ts: datetime        # Instante local de la respuesta.
    study_date: date    # Día de estudio de la respuesta, teniendo en cuenta las 04:00.
    exercise: str       # Clave del ejercicio o de la prueba de nivel.
    correct: bool       # Resultado de la evaluación.
    response_ms: int    # Milisegundos entre mostrar la pregunta y contestar.
    answer: str | None  # Texto respondido o None para «No sé».
    introduced: bool    # Si esta respuesta consumió una plaza de tarjeta nueva.


def card_from_row(row: sqlite3.Row) -> Card:
    return Card(row["item_id"], row["box"],
                date.fromisoformat(row["due_date"]) if row["due_date"] else None,
                row["streak"], row["lapses"],
                datetime.fromisoformat(row["first_seen"]) if row["first_seen"] else None,
                datetime.fromisoformat(row["last_seen"]) if row["last_seen"] else None)


class Store:
    def __init__(self, path: Path, config: Config):
        self.path = path           # Ruta de la base de datos.
        self.config = config       # Valores iniciales y reglas de copias.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1, SCHEMA_VERSION):
                raise ValueError(f"Versión de base de datos incompatible ({version}).")
            if version == 1:
                self.backup_before_migration()
                db.execute("""ALTER TABLE items_state ADD COLUMN item_type TEXT NOT NULL
                              DEFAULT 'kana' CHECK (item_type IN ('kana','vocab'))""")
            # executescript cerraría la transacción antes de terminar la migración.
            for statement in SCHEMA.split(";"):
                if statement.strip():
                    db.execute(statement)
            db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            for key, value in self.defaults().items():
                db.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", (key, json.dumps(value)))

    def backup_before_migration(self):
        folder = self.path.parent / "backups"
        folder.mkdir(exist_ok=True)
        with NamedTemporaryFile(dir=folder, delete=False, prefix="antes-v2-", suffix=".tmp") as temp:
            path = Path(temp.name)
        try:
            # Una segunda conexión lee la instantánea mientras la primera bloquea escrituras.
            with self.connection() as source, closing(sqlite3.connect(path)) as target:
                source.backup(target)
                if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("La copia previa a la migración está dañada.")
            path.replace(path.with_suffix(".db"))
        finally:
            path.unlink(missing_ok=True)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def defaults(self) -> dict:
        return {
            "new_per_day": self.config.new_per_day, "session_size": self.config.session_size,
            "new_per_day_vocab": self.config.new_per_day_vocab,
            "stuck_threshold": self.config.stuck_threshold, "unlocked_lesson": 1,
            "vocab_visited": False,
            "placement_done": False, "unlocked_groups": [],
        }

    def cards(self) -> dict[str, Card]:
        with self.connection() as db:
            return {row["item_id"]: card_from_row(row) for row in db.execute("SELECT * FROM items_state")}

    def settings(self) -> dict:
        with self.connection() as db:
            return {row["key"]: json.loads(row["value"]) for row in db.execute("SELECT * FROM settings")}

    @staticmethod
    def write_values(db, values: dict):
        db.executemany("INSERT OR REPLACE INTO settings VALUES (?, ?)",
                       ((key, json.dumps(value)) for key, value in values.items()))

    def set_values(self, values: dict):
        with self.connection() as db:
            self.write_values(db, values)

    def words(self):
        with self.connection() as db:
            return [dict(row) for row in db.execute("SELECT * FROM words ORDER BY item_id")]

    def notes(self):
        with self.connection() as db:
            return dict(db.execute("SELECT item_id, note FROM notes"))

    @staticmethod
    def write_note(db, item_id, note):
        if note:
            db.execute("INSERT OR REPLACE INTO notes VALUES (?, ?)", (item_id, note))
        else:
            db.execute("DELETE FROM notes WHERE item_id = ?", (item_id,))

    def save_word(self, item_id, note, word=None):
        with self.connection() as db:
            if word:
                db.execute("INSERT OR REPLACE INTO words VALUES (?, ?, ?, ?, ?)",
                           (item_id, word["jp"], word["reading"], word["es"], word["pos"]))
            self.write_note(db, item_id, note)

    def delete_word(self, item_id):
        with self.connection() as db:
            for table in ("words", "notes", "items_state", "review_log"):
                db.execute(f"DELETE FROM {table} WHERE item_id = ?", (item_id,))
            db.execute("DELETE FROM confusions WHERE shown_id = ? OR answered_id = ?", (item_id, item_id))

    def record(self, card: Card, review: Review, *, answered_id: str | None = None,
               values: dict | None = None, item_type: str = "kana", inferred: tuple[Card, ...] = ()):
        """Guarda la respuesta y cualquier colocación de la lección en la misma transacción."""
        with self.connection() as db:
            db.executemany(
                "INSERT OR REPLACE INTO items_state VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ((row.item_id, row.box, row.due_date.isoformat() if row.due_date else None,
                  row.streak, row.lapses, row.first_seen.isoformat() if row.first_seen else None,
                  row.last_seen.isoformat() if row.last_seen else None, item_type)
                 for row in (card, *inferred)),
            )
            db.execute("""
                INSERT INTO review_log (item_id, ts, study_date, exercise, correct, response_ms, answer, introduced)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (review.item_id, review.ts.isoformat(), review.study_date.isoformat(), review.exercise,
                  review.correct, review.response_ms, review.answer, review.introduced))
            if answered_id and answered_id != card.item_id and not review.correct:
                db.execute("""
                    INSERT INTO confusions VALUES (?, ?, 1, ?)
                    ON CONFLICT(shown_id, answered_id) DO UPDATE
                    SET count = count + 1, last_ts = excluded.last_ts
                """, (card.item_id, answered_id, review.ts.isoformat()))
            if values:
                self.write_values(db, values)

    def new_today(self, today: date, item_type: str | None = None) -> int:
        with self.connection() as db:
            return db.execute(
                """SELECT COUNT(*) FROM review_log JOIN items_state USING(item_id)
                   WHERE introduced = 1 AND study_date = ? AND (? IS NULL OR item_type = ?)""",
                (today.isoformat(), item_type, item_type)
            ).fetchone()[0]

    def placement_seen(self) -> set[str]:
        with self.connection() as db:
            return {row[0] for row in db.execute("SELECT item_id FROM review_log WHERE exercise = 'placement'")}

    def activity_days(self) -> set[date]:
        with self.connection() as db:
            return {date.fromisoformat(row[0]) for row in db.execute("SELECT DISTINCT study_date FROM review_log")}

    def failure_counts(self, limit: int, item_type: str = "kana") -> list[dict]:
        with self.connection() as db:
            return [dict(row) for row in db.execute("""
                SELECT item_id, COUNT(*) AS count FROM review_log JOIN items_state USING(item_id)
                WHERE correct = 0 AND item_type = ?
                GROUP BY item_id ORDER BY count DESC, item_id LIMIT ?
            """, (item_type, limit))]

    def confusions(self) -> list[dict]:
        with self.connection() as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM confusions ORDER BY count DESC, last_ts DESC, shown_id, answered_id"
            )]

    def export(self) -> dict:
        """Lee una instantánea consistente que se puede importar en otro equipo."""
        with self.connection() as db:
            db.execute("BEGIN")
            snapshot = {table: [dict(row) for row in db.execute(f"SELECT * FROM {table} ORDER BY {order}")]
                        for table, order in (("items_state", "item_id"), ("review_log", "id"),
                                             ("confusions", "shown_id, answered_id"),
                                             ("words", "item_id"), ("notes", "item_id"))}
            snapshot["settings"] = {row[0]: json.loads(row[1]) for row in db.execute(
                "SELECT key, value FROM settings ORDER BY key"
            )}
            snapshot["schema_version"] = SCHEMA_VERSION
        return snapshot

    def reset(self):
        """Vacía el progreso y restablece las preferencias en una transacción."""
        self.replace_data({name: [] for name in COLUMNS}, self.defaults())

    def restore(self, snapshot: dict, known_ids: set[str], vocab_ids: set[str] | None = None):
        """Valida primero la estructura. Cualquier fallo de SQLite revierte todo."""
        if not isinstance(snapshot, dict) or type(snapshot.get("schema_version")) is not int:
            raise ValueError("Formato de copia incompatible.")
        if snapshot["schema_version"] == 1:
            vocab_ids = set()
            if (set(snapshot) != {"items_state", "review_log", "confusions", "settings", "schema_version"}
                    or not isinstance(snapshot["items_state"], list)
                    or not isinstance(snapshot["settings"], dict)
                    or set(snapshot["settings"]) != {"placement_done", "unlocked_groups", "new_per_day", "session_size"}
                    or any(not isinstance(row, dict) or "item_type" in row for row in snapshot["items_state"])):
                raise ValueError("Copia de Fase 1 incompleta.")
            snapshot = dict(snapshot, schema_version=2, words=[], notes=[],
                            items_state=[dict(row, item_type="kana") for row in snapshot["items_state"]],
                            settings=self.defaults() | snapshot["settings"])
        elif snapshot["schema_version"] != SCHEMA_VERSION or set(snapshot) != {*COLUMNS, "settings", "schema_version"}:
            raise ValueError("Formato o versión de copia incompatible.")
        if not isinstance(snapshot["words"], list):
            raise ValueError("Lista de palabras inválida.")
        own = set()
        for word in snapshot["words"]:
            if not isinstance(word, dict) or set(word) != set(COLUMNS["words"]):
                raise ValueError("Palabra incompleta.")
            validate_word(word)
            own.add(word["item_id"])
        vocabulary = (vocab_ids or set()) | own
        known_ids = known_ids | vocabulary
        settings = snapshot["settings"]
        if not isinstance(settings, dict) or set(settings) != set(self.defaults()):
            raise ValueError("Faltan ajustes de la copia.")
        if (
            type(settings["new_per_day"]) is not int
            or not 0 <= settings["new_per_day"] <= self.config.new_per_day_max
            or type(settings["session_size"]) is not int
            or not 1 <= settings["session_size"] <= self.config.session_size_max
            or type(settings["new_per_day_vocab"]) is not int
            or not 0 <= settings["new_per_day_vocab"] <= self.config.new_per_day_max
            or type(settings["stuck_threshold"]) is not int or settings["stuck_threshold"] < 1
            or type(settings["unlocked_lesson"]) is not int or not 1 <= settings["unlocked_lesson"] <= 23
            or type(settings["vocab_visited"]) is not bool
            or type(settings["placement_done"]) is not bool
            or not isinstance(settings["unlocked_groups"], list)
            or any(not isinstance(group, str) for group in settings["unlocked_groups"])
        ):
            raise ValueError("La copia contiene ajustes inválidos.")

        for table, columns in COLUMNS.items():
            rows = snapshot[table]
            if not isinstance(rows, list):
                raise ValueError(f"La copia debe contener una lista en {table}.")
            for row in rows:
                if not isinstance(row, dict) or set(row) != set(columns):
                    raise ValueError(f"Registro incompleto en {table}.")
                valid_ids = known_ids
                if table == "notes":
                    valid_ids = vocabulary
                elif table == "confusions":
                    valid_ids = known_ids - vocabulary
                validate_row(row, valid_ids)
                if table == "items_state":
                    expected = "vocab" if row["item_id"] in vocabulary else "kana"
                    if row["item_type"] != expected:
                        raise ValueError("Tipo de ficha incompatible.")
        try:
            self.replace_data(snapshot, settings)
        except (sqlite3.IntegrityError, OverflowError) as error:
            raise ValueError("Los registros no cumplen las reglas de la base de datos.") from error

    def replace_data(self, tables: dict, settings: dict):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            for table, columns in COLUMNS.items():
                db.execute(f"DELETE FROM {table}")
                marks = ", ".join("?" for _ in columns)
                db.executemany(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})",
                               ([row[col] for col in columns] for row in tables[table]))
            db.execute("DELETE FROM settings")
            self.write_values(db, settings)

    def backup_if_due(self, now: datetime) -> Path | None:
        folder = self.path.parent / "backups"  # Directorio privado de las copias automáticas.
        copies = []
        for path in folder.glob("progreso-*.json"):
            try:
                timestamp = datetime.strptime(path.stem, BACKUP_FORMAT)
            except ValueError:
                continue
            copies.append((timestamp, path))
        copies.sort()
        starts = self.config.day_starts_hour
        if copies and (study_day(now, starts) - study_day(copies[-1][0], starts)).days < self.config.backup_interval_days:
            return None

        folder.mkdir(exist_ok=True)
        destination = folder / f"{now.strftime(BACKUP_FORMAT)}.json"
        # Escribe un archivo temporal y muévelo completo, como un sobre ya cerrado.
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as temp:
            temporary = Path(temp.name)
            try:
                json.dump(self.export(), temp, ensure_ascii=False)
            except Exception:
                temp.close()
                temporary.unlink(missing_ok=True)
                raise
        try:
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)

        # El archivo recién escrito cuenta como una de las copias conservadas.
        for _, path in copies[:max(0, len(copies) - self.config.backup_keep + 1)]:
            path.unlink()
        return destination


def validate_row(row: dict, known_ids: set[str]):
    """Revisa los tipos de un registro antes de que SQLite convierta los valores."""
    for key, value in row.items():
        if key in ("item_id", "shown_id", "answered_id"):
            if not isinstance(value, str) or value not in known_ids:
                raise ValueError("La copia hace referencia a un ítem desconocido.")
        elif key in ("box", "streak", "lapses", "id", "count", "response_ms", "correct", "introduced"):
            if type(value) is not int:
                raise ValueError(f"Se esperaba un entero en {key}.")
        elif key in ("due_date", "study_date", "ts", "first_seen", "last_seen", "last_ts"):
            if value is None and key in ("due_date", "first_seen", "last_seen"):
                continue
            if not isinstance(value, str):
                raise ValueError(f"Se esperaba una fecha en {key}.")
            parser = date.fromisoformat if key in ("due_date", "study_date") else datetime.fromisoformat
            parser(value)
        elif not isinstance(value, str) and (key != "answer" or value is not None):
            raise ValueError(f"Se esperaba texto en {key}.")
