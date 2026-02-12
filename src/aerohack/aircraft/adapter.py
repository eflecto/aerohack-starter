from __future__ import annotations

from typing import Dict, List, Tuple
import math

from shapely.geometry import LineString, Polygon

from aerohack.core.model import Activity, ResourceLimit, TimeWindow, Transition


def segment_allowed(p0: Tuple[float, float], p1: Tuple[float, float], nofly: List[Polygon]) -> bool:
    """Проверка, что отрезок не пересекает ни один no-fly полигон."""
    seg = LineString([p0, p1])
    return all(not seg.intersects(poly) for poly in nofly)


def _nearest_neighbour_order(points: List[Tuple[float, float]]) -> List[int]:
    """
    Простейшая эвристика построения порядка обхода точек:
    nearest-neighbour от первой точки.
    """
    if not points:
        return []
    remaining = list(range(len(points)))
    order = [remaining.pop(0)]
    while remaining:
        last_idx = order[-1]
        lx, ly = points[last_idx]
        # выбираем ближайшую ещё не посещённую
        next_idx = min(
            remaining,
            key=lambda j: math.hypot(points[j][0] - lx, points[j][1] - ly),
        )
        remaining.remove(next_idx)
        order.append(next_idx)
    return order


def build_aircraft_problem(
    waypoints_xy: List[Tuple[float, float]],
    speed_mps: float,
    nofly: List[Polygon],
    battery_wh: float = 300.0,
    power_w: float = 120.0,
    use_heuristic_route: bool = True,
) -> Tuple[List[Activity], List[Transition], Dict[str, ResourceLimit], str]:
    """
    Адаптер aircraft-задачи в unified Activity-модель.

    Порядок обхода:
    - по умолчанию используется эвристика nearest-neighbour;
    - если `use_heuristic_route=False`, используется исходный порядок точек.
    """

    activities: List[Activity] = []
    transitions: List[Transition] = []

    order = _nearest_neighbour_order(waypoints_xy) if use_heuristic_route else list(
        range(len(waypoints_xy))
    )
    for i in range(len(order) - 1):
        a, b = order[i], order[i + 1]
        p0, p1 = waypoints_xy[a], waypoints_xy[b]

        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        duration = max(1, int(dist / speed_mps))

        # Если лег пересекает no-fly, пока не строим обход, а только помечаем meta-флагом.
        # Это позволит пайплайну работать и явно увидеть violation в отчёте/валидации.
        intersects_nfz = not segment_allowed(p0, p1, nofly)

        activities.append(
            Activity(
                name=f"leg_{a}_{b}",
                duration=duration,
                windows=[TimeWindow(0, 24 * 3600)],
                energy_rate=power_w / 3600.0,
                value=0.0,
                meta={
                    "from": a,
                    "to": b,
                    "dist_m": dist,
                    "geofence_intersect": bool(intersects_nfz),
                },
            )
        )

        if i > 0:
            transitions.append(
                Transition(
                    a=f"leg_{order[i-1]}_{a}",
                    b=f"leg_{a}_{b}",
                    min_gap=0,
                )
            )

    resources = {
        "battery": ResourceLimit(
            name="battery",
            min_level=0.0,
            max_level=battery_wh,
            initial=battery_wh,
        )
    }
    objective_mode = "min_end_time"
    return activities, transitions, resources, objective_mode

