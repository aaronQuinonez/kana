"""Configuración del archivero y de la aplicación, leída una vez al arrancar."""

from dataclasses import dataclass, fields
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    """Los enteros de tiempo se expresan en la unidad que indica su nombre."""

    # Posición de la lista = cajón. Su número guarda los días hasta el repaso.
    intervals_days: tuple[int, ...]
    new_retry_days: int         # Espera si una tarjeta nueva tuvo un acierto lento.
    fast_ms: int                # Límite de un acierto rápido al estudiar.
    vocab_fast_ms: int         # Tiempo para subir una palabra.
    new_per_day_vocab: int     # Cupo independiente de palabras.
    stuck_threshold: int       # Fallos que marcan una ficha atascada.
    quiz_size: int             # Palabras de la prueba rápida.
    quiz_pass: int             # Aciertos para colocar el resto de la lección.
    quiz_fast_box: int         # Destino de un acierto rápido.
    quiz_slow_box: int         # Destino de un acierto lento o inferido.
    placement_fast_ms: int      # Límite de rapidez durante la prueba de nivel.
    placement_fast_box: int     # Cajón inicial de un acierto rápido en la prueba.
    placement_slow_box: int     # Cajón inicial de un acierto lento en la prueba.
    failure_box: int            # Cajón al que se mueve un error durante un repaso.
    day_starts_hour: int        # Hora local a la que empieza el día de estudio.
    new_per_day: int            # Cupo inicial de tarjetas nuevas.
    session_size: int           # Total inicial de tarjetas distintas de una sesión.
    new_per_day_max: int        # Límite del ajuste de nuevas por día.
    session_size_max: int       # Límite del ajuste de tamaño de sesión.
    retry_gap: tuple[int, int]  # Mínimo y máximo de preguntas entre intentos.
    backlog_multiplier: int     # Cuántas sesiones pendientes activan el aviso.
    unlock_percent: int         # Porcentaje que exige pasar al siguiente grupo.
    unlock_min_box: int         # Cajón mínimo para sumar al porcentaje anterior.
    advanced_from_box: int      # Primer cajón que permite ejercicios avanzados.
    options_count: int          # Opciones por pregunta de selección.
    top_failures: int           # Número de filas en la lista de fallos.
    backup_interval_days: int   # Días entre copias automáticas.
    backup_keep: int            # Número de archivos de copia que se conservan.
    backup_check_seconds: int   # Frecuencia con que el servidor busca copias pendientes.

    @property
    def mastered_box(self) -> int:
        """Devuelve la posición del último cajón, que indica dominio."""
        return len(self.intervals_days) - 1


def load_config(path: Path = ROOT / "config.json") -> Config:
    """Convierte el archivo editable en valores de solo lectura en la app."""
    values = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(values, dict) or set(values) != {field.name for field in fields(Config)}:
        raise ValueError("Las claves de config.json no coinciden con la configuración de Kana.")
    for key, value in values.items():
        if key in ("intervals_days", "retry_gap"):
            if not isinstance(value, list) or any(type(number) is not int for number in value):
                raise ValueError(f"{key} requiere una lista de números enteros.")
            values[key] = tuple(value)
        elif type(value) is not int:
            raise ValueError(f"{key} requiere un número entero.")
    config = Config(**values)
    if (
        len(config.intervals_days) != 6
        or config.intervals_days[0] != 0
        or any(days <= 0 for days in config.intervals_days[1:])
        or not 0 <= config.day_starts_hour <= 23
        or not 0 <= config.new_per_day <= config.new_per_day_max
        or not 0 <= config.new_per_day_vocab <= config.new_per_day_max
        or not 1 <= config.quiz_pass <= config.quiz_size
        or not 1 <= config.session_size <= config.session_size_max
        or not 2 <= config.options_count <= 4
        or not 1 <= config.unlock_percent <= 100
        or len(config.retry_gap) != 2
        or not 0 <= config.retry_gap[0] <= config.retry_gap[1]
        or any(not 1 <= box <= config.mastered_box for box in (
            config.placement_fast_box, config.placement_slow_box, config.failure_box,
            config.quiz_fast_box, config.quiz_slow_box,
            config.unlock_min_box, config.advanced_from_box,
        ))
        or any(value <= 0 for value in (
            config.new_retry_days, config.vocab_fast_ms, config.stuck_threshold, config.fast_ms, config.placement_fast_ms,
            config.backlog_multiplier, config.top_failures, config.backup_interval_days,
            config.backup_keep, config.backup_check_seconds,
        ))
    ):
        raise ValueError("Revisa los intervalos, límites y cajones de config.json.")
    return config
