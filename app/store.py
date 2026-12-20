"""Persistencia SQLite. Cada evaluación se guarda en una sola transacción."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
import json
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from .clock import study_day
from .config import Config
from .engine import Card

SCHEMA_VERSION = 1   # Número de versión para migrar la base de datos en fases futuras.
BACKUP_FORMAT = "progreso-%Y-%m-%d_%H%M%S_%f"

# Las columnas se usan también en el formato portátil de las copias JSON.
COLUMNS = {
    "items_state": ("item_id", "box", "due_date", "streak", "lapses", "first_seen", "last_seen"),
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
    last_seen TEXT
);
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
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, SCHEMA_VERSION):
                raise ValueError(f"Versión de base de datos incompatible ({version}).")
            db.executescript(SCHEMA)
            db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            for key, value in self.defaults().items():
                db.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", (key, json.dumps(value)))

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

    def record(self, card: Card, review: Review, *, answered_id: str | None = None,
               values: dict | None = None):
        """Guarda la ficha, su evaluación y la confusión como una sola operación."""
        with self.connection() as db:
            db.execute(
                "INSERT OR REPLACE INTO items_state VALUES (?, ?, ?, ?, ?, ?, ?)",
                (card.item_id, card.box, card.due_date.isoformat() if card.due_date else None,
                 card.streak, card.lapses, card.first_seen.isoformat() if card.first_seen else None,
                 card.last_seen.isoformat() if card.last_seen else None),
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

    def new_today(self, today: date) -> int:
        with self.connection() as db:
            return db.execute(
                "SELECT COUNT(*) FROM review_log WHERE introduced = 1 AND study_date = ?", (today.isoformat(),)
            ).fetchone()[0]

    def placement_seen(self) -> set[str]:
        with self.connection() as db:
            return {row[0] for row in db.execute("SELECT item_id FROM review_log WHERE exercise = 'placement'")}

    def activity_days(self) -> set[date]:
        with self.connection() as db:
            return {date.fromisoformat(row[0]) for row in db.execute("SELECT DISTINCT study_date FROM review_log")}

    def failure_counts(self, limit: int) -> list[dict]:
        with self.connection() as db:
            return [dict(row) for row in db.execute("""
                SELECT item_id, COUNT(*) AS count FROM review_log WHERE correct = 0
                GROUP BY item_id ORDER BY count DESC, item_id LIMIT ?
            """, (limit,))]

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
                                             ("confusions", "shown_id, answered_id"))}
            snapshot["settings"] = {row[0]: json.loads(row[1]) for row in db.execute(
                "SELECT key, value FROM settings ORDER BY key"
            )}
            snapshot["schema_version"] = SCHEMA_VERSION
        return snapshot

    def reset(self):
        """Vacía el progreso y restablece las preferencias en una transacción."""
        self.replace_data({name: [] for name in COLUMNS}, self.defaults())

    def restore(self, snapshot: dict, known_ids: set[str]):
        """Valida primero la estructura. Cualquier fallo de SQLite revierte todo."""
        if (
            not isinstance(snapshot, dict) or type(snapshot.get("schema_version")) is not int
            or snapshot["schema_version"] != SCHEMA_VERSION
            or set(snapshot) != {*COLUMNS, "settings", "schema_version"}
        ):
            raise ValueError("Formato o versión de copia incompatible.")
        settings = snapshot["settings"]
        if not isinstance(settings, dict) or set(settings) != set(self.defaults()):
            raise ValueError("Faltan ajustes de la copia.")
        if (
            type(settings["new_per_day"]) is not int
            or not 0 <= settings["new_per_day"] <= self.config.new_per_day_max
            or type(settings["session_size"]) is not int
            or not 1 <= settings["session_size"] <= self.config.session_size_max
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
                validate_row(row, known_ids)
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
