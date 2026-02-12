from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class TimeWindow:
    """Допустимое временное окно для начала активности (в секундах от t0)."""

    start: int
    end: int  # exclusive


@dataclass
class Activity:
    """
    Унифицированная активность для aircraft и spacecraft.

    - name: уникальный идентификатор
    - duration: длительность в секундах
    - windows: список допустимых окон старта
    - energy_rate: потребление (>0) или генерация (<0) энергии (Wh/сек)
    - value: "ценность" (science value, приоритета и т.п.)
    - meta: произвольные дополнительные поля, зависящие от домена
    """

    name: str
    duration: int
    windows: List[TimeWindow]
    energy_rate: float = 0.0
    value: float = 0.0
    meta: Optional[Dict] = None


@dataclass
class Transition:
    """Минимальный разрыв по времени между окончанием A и началом B."""

    a: str
    b: str
    min_gap: int


@dataclass
class ResourceLimit:
    """Простая модель ресурса (например, батарея)."""

    name: str
    min_level: float
    max_level: float
    initial: float

