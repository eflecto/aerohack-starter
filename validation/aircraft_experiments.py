"""
Эксперименты для aircraft:
- сравнение маршрута "по порядку" и по эвристике nearest-neighbour,
- кривая зависимости Monte-Carlo success rate от дисперсии мощности.

Результаты сохраняются в `outputs/validation/aircraft_*.csv`.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, List
import sys

import numpy as np
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parent.parent

# Доступ к `aerohack` через src/ при запуске как модуля.
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from aerohack.aircraft.adapter import build_aircraft_problem
from aerohack.aircraft.sim import AircraftSimConfig, monte_carlo_energy, simulate_aircraft_plan
from aerohack.aircraft.validate import check_geofence
from aerohack.core.engine import UnifiedCPSATEngine
from run_all import _latlon_to_local_xy


OUT = ROOT / "outputs" / "validation"
DATA_DIR = ROOT / "outputs" / "data"


def _load_aircraft_example() -> Dict[str, Any]:
    import json

    data = json.loads((DATA_DIR / "aircraft_example.json").read_text())
    return data


def experiment_routes() -> None:
    """Сравнение порядка точек: исходный vs nearest-neighbour."""
    OUT.mkdir(parents=True, exist_ok=True)
    data = _load_aircraft_example()
    waypoints = data["waypoints"]
    wp_xy = _latlon_to_local_xy(waypoints)

    from shapely.geometry import Polygon

    nofly_polys: List[Polygon] = []
    for nfz in data.get("no_fly_zones", []):
        poly_latlon = nfz["polygon"]
        pts = [{"lat": lat, "lon": lon} for lat, lon in poly_latlon]
        pts_xy = _latlon_to_local_xy(pts)
        nofly_polys.append(Polygon(pts_xy))

    rows: List[Dict[str, Any]] = []
    for use_heur in (False, True):
        activities, transitions, resources, obj = build_aircraft_problem(
            waypoints_xy=wp_xy,
            speed_mps=20.0,
            nofly=nofly_polys,
            battery_wh=300.0,
            power_w=120.0,
            use_heuristic_route=use_heur,
        )
        engine = UnifiedCPSATEngine(horizon_s=sum(a.duration for a in activities) * 2, step_s=30)
        res = engine.solve(
            activities=activities,
            transitions=transitions,
            resources=resources,
            objective_mode=obj,
            time_limit_s=5.0,
            seed=1,
            force_all_chosen=True,
        )
        sim_cfg = AircraftSimConfig(power_w=120.0, battery_wh=300.0)
        sim_res = simulate_aircraft_plan(activities, res, sim_cfg)
        geo = check_geofence(activities, wp_xy, nofly_polys)

        rows.append(
            {
                "use_heuristic_route": int(use_heur),
                "total_time_s": sim_res.total_time_s,
                "total_energy_wh": sim_res.total_energy_wh,
                "min_battery_wh": sim_res.min_battery_wh,
                "total_distance_m": geo.total_distance_m,
                "geofence_violations": geo.violating_legs,
            }
        )

    with (OUT / "aircraft_routes_comparison.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "use_heuristic_route",
                "total_time_s",
                "total_energy_wh",
                "min_battery_wh",
                "total_distance_m",
                "geofence_violations",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def experiment_monte_carlo_curve() -> None:
    """Строит кривую зависимости success_rate от sigma мощности."""
    OUT.mkdir(parents=True, exist_ok=True)
    data = _load_aircraft_example()
    waypoints = data["waypoints"]
    wp_xy = _latlon_to_local_xy(waypoints)

    from shapely.geometry import Polygon

    nofly_polys: List[Polygon] = []
    for nfz in data.get("no_fly_zones", []):
        poly_latlon = nfz["polygon"]
        pts = [{"lat": lat, "lon": lon} for lat, lon in poly_latlon]
        pts_xy = _latlon_to_local_xy(pts)
        nofly_polys.append(Polygon(pts_xy))

    activities, transitions, resources, obj = build_aircraft_problem(
        waypoints_xy=wp_xy,
        speed_mps=20.0,
        nofly=nofly_polys,
        battery_wh=300.0,
        power_w=120.0,
        use_heuristic_route=True,
    )
    engine = UnifiedCPSATEngine(horizon_s=sum(a.duration for a in activities) * 2, step_s=30)
    res = engine.solve(
        activities=activities,
        transitions=transitions,
        resources=resources,
        objective_mode=obj,
        time_limit_s=5.0,
        seed=1,
    )
    sim_cfg = AircraftSimConfig(power_w=120.0, battery_wh=300.0)

    sigmas = np.linspace(0.0, 0.3, 7)
    rows: List[Dict[str, Any]] = []
    for s in sigmas:
        mc = monte_carlo_energy(activities, res, sim_cfg, n_runs=200, power_sigma_frac=float(s))
        rows.append(
            {
                "power_sigma_frac": float(s),
                "success_rate": mc["success_rate"],
                "worst_min_battery_wh": mc["worst_min_battery_wh"],
            }
        )

    with (OUT / "aircraft_monte_carlo_curve.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["power_sigma_frac", "success_rate", "worst_min_battery_wh"],
        )
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    experiment_routes()
    experiment_monte_carlo_curve()
    print("Aircraft experiments written to outputs/validation/")


if __name__ == "__main__":
    main()

