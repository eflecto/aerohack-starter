from __future__ import annotations

"""
Простейший валидатор для aircraft:
- проверяет, что route/legs не пересекают no-fly полигоны,
- собирает summary по расстояниям.

Основная геометрическая проверка уже выполняется при построении legs,
но здесь мы дублируем её как явный валидатор, чтобы получать отчёт.
"""

from dataclasses import dataclass
from typing import Iterable, List, Tuple

from shapely.geometry import LineString, Polygon

from aerohack.core.model import Activity


@dataclass
class GeofenceReport:
    total_legs: int
    violating_legs: int
    total_distance_m: float


def check_geofence(
    activities: Iterable[Activity],
    waypoints_xy: List[Tuple[float, float]],
    nofly: List[Polygon],
) -> GeofenceReport:
    total_legs = 0
    violating_legs = 0
    total_dist = 0.0

    for a in activities:
        if not a.name.startswith("leg_"):
            continue
        meta = a.meta or {}
        i = meta.get("from")
        j = meta.get("to")
        if i is None or j is None:
            continue
        total_legs += 1
        p0 = waypoints_xy[i]
        p1 = waypoints_xy[j]
        seg = LineString([p0, p1])
        if any(seg.intersects(poly) for poly in nofly):
            violating_legs += 1
        total_dist += float(meta.get("dist_m", 0.0))

    return GeofenceReport(
        total_legs=total_legs,
        violating_legs=violating_legs,
        total_distance_m=total_dist,
    )

