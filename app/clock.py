"""Reloj de pared para fechas y cronómetro para medir respuestas."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from time import monotonic
from typing import Protocol


class Clock(Protocol):
    """El servidor puede recibir un reloj falso con estos dos métodos."""

    def now(self) -> datetime: ...
    def timer(self) -> float: ...


@dataclass(frozen=True)
class SystemClock:
    # days_ahead es un entero de días locales que suma el modo de desarrollo.
    days_ahead: int = 0

    def now(self) -> datetime:
        local_time = datetime.now()
        return (local_time + timedelta(days=self.days_ahead)).astimezone()

    def timer(self) -> float:
        """Devuelve segundos de un cronómetro que no cambia al ajustar la hora."""
        return monotonic()


def study_day(now: datetime, starts_hour: int) -> date:
    """Antes de la hora de corte, la fecha de estudio sigue siendo la de ayer."""
    return now.date() - timedelta(days=int(now.hour < starts_hour))
