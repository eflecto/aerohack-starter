from __future__ import annotations

"""
Упрощённые сущности и заготовки для орбиты и окон видимости/контакта.

Важно: это именно STRUCTURE-уровень. Здесь определены типы и интерфейсы
для:
- параметров орбиты,
- наземных целей и станций,
- окон наблюдения и контакта,
- функций генерации окон.

Конкретную математику (two-body, SGP4, и т.п.) можно реализовать позже,
не ломая общий интерфейс.
"""

from dataclasses import dataclass
from typing import List


@dataclass
class OrbitParams:
    """
    Упрощённое описание орбиты.

    В минимальном варианте можно хранить:
    - высоту и наклонение,
    - период,
    - TLE-строки (если используется SGP4).
    """

    name: str
    altitude_km: float | None = None
    inclination_deg: float | None = None
    tle_line1: str | None = None
    tle_line2: str | None = None


@dataclass
class GroundTarget:
    """Цель наблюдения на поверхности Земли."""

    name: str
    lat_deg: float
    lon_deg: float
    value: float = 1.0


@dataclass
class GroundStation:
    """Наземная станция для даунлинков."""

    name: str
    lat_deg: float
    lon_deg: float


@dataclass
class TimeWindow:
    """Временное окно (в секундах от общего t0)."""

    start_s: int
    end_s: int  # exclusive


@dataclass
class VisibilityWindow:
    """Окно видимости цели спутником."""

    target: str
    window: TimeWindow


@dataclass
class ContactWindow:
    """Окно радиосвязи со станцией."""

    station: str
    window: TimeWindow


def compute_visibility_windows(
    orbit: OrbitParams,
    targets: List[GroundTarget],
    t0_s: int,
    t1_s: int,
    step_s: int = 30,
) -> List[VisibilityWindow]:
    """
    Очень упрощённая генерация окон видимости.

    Цель: дать рабочую модель для end-to-end пайплайна, не претендуя
    на реализм орбиты. Логика:
    - считаем, что за "орбитальный период" спутник может наблюдать
      каждую цель примерно один раз;
    - период задаём грубо по высоте (или фиксированно, если её нет);
    - для каждой цели создаём по одному окну в каждом периоде на интервале [t0, t1].

    Это легко заменить на реалистичную модель позже, сохранив интерфейс.
    """
    _ = step_s  # пока не используем

    # Грубая оценка периода: если задана высота, используем её, иначе фиксированное значение.
    if orbit.altitude_km is not None:
        # LEO ~ 90–100 минут, чуть варьируем по высоте
        base_period_s = 5400  # 90 минут
    else:
        base_period_s = 5400

    windows: List[VisibilityWindow] = []
    if t1_s <= t0_s:
        return windows

    current_start = t0_s
    while current_start < t1_s:
        current_end = min(current_start + base_period_s // 8, t1_s)
        # Для каждой цели создаём одно окно в этом "орбитальном цикле"
        for tgt in targets:
            windows.append(
                VisibilityWindow(
                    target=tgt.name,
                    window=TimeWindow(start_s=current_start, end_s=current_end),
                )
            )
        current_start += base_period_s

    return windows


def compute_contact_windows(
    orbit: OrbitParams,
    stations: List[GroundStation],
    t0_s: int,
    t1_s: int,
    step_s: int = 30,
) -> List[ContactWindow]:
    """
    Очень упрощённая генерация окон контакта с наземными станциями.

    Идея:
    - считаем, что каждую орбиту существует одно окно связи с каждой
      станцией;
    - окно связи начинается немного позже окна видимости и длится
      заданную долю периода.
    """
    _ = step_s

    if orbit.altitude_km is not None:
        base_period_s = 5400
    else:
        base_period_s = 5400

    windows: List[ContactWindow] = []
    if t1_s <= t0_s:
        return windows

    current_start = t0_s + base_period_s // 4
    while current_start < t1_s:
        current_end = min(current_start + base_period_s // 10, t1_s)
        for gs in stations:
            windows.append(
                ContactWindow(
                    station=gs.name,
                    window=TimeWindow(start_s=current_start, end_s=current_end),
                )
            )
        current_start += base_period_s

    return windows


