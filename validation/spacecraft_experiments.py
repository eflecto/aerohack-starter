"""
Эксперименты для spacecraft:
- зависимость метрик от вместимости батареи,
- зависимость duty-cycle proxy от max_ops_per_bucket.

Результаты сохраняются в `outputs/validation/spacecraft_*.csv`.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, List
import sys

ROOT = Path(__file__).resolve().parent.parent

# Доступ к `aerohack` через src/ при запуске как модуля.
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from aerohack.spacecraft.adapter import SpacecraftConfig, build_spacecraft_problem
from aerohack.spacecraft.orbit import (
    GroundStation,
    GroundTarget,
    OrbitParams,
    compute_contact_windows,
    compute_visibility_windows,
)
from aerohack.spacecraft.validate import check_duty_cycle
from aerohack.core.engine import UnifiedCPSATEngine


OUT = ROOT / "outputs" / "validation"
DATA_DIR = ROOT / "outputs" / "data" / "data"


def _load_spacecraft_example() -> Dict[str, Any]:
    import json

    data = json.loads((DATA_DIR / "spacecraft_example.json").read_text())
    return data


def _build_base_inputs() -> Dict[str, Any]:
    data = _load_spacecraft_example()
    orbit = OrbitParams(name="demo_orbit", altitude_km=500.0, inclination_deg=97.0)
    targets = [
        GroundTarget(name=t["name"], lat_deg=t["lat"], lon_deg=t["lon"], value=float(t.get("value", 1.0)))
        for t in data.get("targets", [])
    ]
    stations = [
        GroundStation(name=g["name"], lat_deg=g["lat"], lon_deg=g["lon"])
        for g in data.get("ground_stations", [])
    ]
    return {"orbit": orbit, "targets": targets, "stations": stations}


def experiment_battery_capacity() -> None:
    """Как меняются метрики при разной вместимости батареи."""
    OUT.mkdir(parents=True, exist_ok=True)
    base = _build_base_inputs()
    orbit: OrbitParams = base["orbit"]
    targets: List[GroundTarget] = base["targets"]
    stations: List[GroundStation] = base["stations"]

    t0_s = 0
    t1_s = 7 * 24 * 3600
    visibility = compute_visibility_windows(orbit, targets, t0_s, t1_s, step_s=60)
    contacts = compute_contact_windows(orbit, stations, t0_s, t1_s, step_s=60)

    capacities = [50.0, 100.0, 200.0, 400.0]
    rows: List[Dict[str, Any]] = []

    for cap in capacities:
        cfg = SpacecraftConfig(battery_wh=cap)
        activities, transitions, resources, obj = build_spacecraft_problem(
            visibility=visibility,
            contacts=contacts,
            cfg=cfg,
        )
        engine = UnifiedCPSATEngine(horizon_s=t1_s, step_s=60)
        res = engine.solve(
            activities=activities,
            transitions=transitions,
            resources=resources,
            objective_mode=obj,
            time_limit_s=10.0,
            seed=1,
        )

        chosen = [a for a in activities if res.chosen.get(a.name, 0) == 1]
        total_value = sum(float(a.value) for a in chosen)
        num_obs = sum(1 for a in chosen if a.name.startswith("OBS_"))
        num_dl = sum(1 for a in chosen if a.name.startswith("DL_"))

        duty = check_duty_cycle(activities=chosen, starts=res.starts)

        rows.append(
            {
                "battery_wh": cap,
                "total_value": total_value,
                "num_obs": num_obs,
                "num_dl": num_dl,
                "worst_bucket_ops": duty.worst_bucket_ops,
                "duty_violated": int(duty.violated),
            }
        )

    with (OUT / "spacecraft_battery_experiment.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "battery_wh",
                "total_value",
                "num_obs",
                "num_dl",
                "worst_bucket_ops",
                "duty_violated",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def experiment_duty_cycle_limit() -> None:
    """Как меняется proxy-нарушение duty-cycle при разных лимитах."""
    OUT.mkdir(parents=True, exist_ok=True)
    base = _build_base_inputs()
    orbit: OrbitParams = base["orbit"]
    targets: List[GroundTarget] = base["targets"]
    stations: List[GroundStation] = base["stations"]

    t0_s = 0
    t1_s = 7 * 24 * 3600
    visibility = compute_visibility_windows(orbit, targets, t0_s, t1_s, step_s=60)
    contacts = compute_contact_windows(orbit, stations, t0_s, t1_s, step_s=60)

    cfg = SpacecraftConfig()
    activities, transitions, resources, obj = build_spacecraft_problem(
        visibility=visibility,
        contacts=contacts,
        cfg=cfg,
    )
    engine = UnifiedCPSATEngine(horizon_s=t1_s, step_s=60)
    res = engine.solve(
        activities=activities,
        transitions=transitions,
        resources=resources,
        objective_mode=obj,
        time_limit_s=10.0,
        seed=1,
    )
    chosen = [a for a in activities if res.chosen.get(a.name, 0) == 1]

    limits = [5, 10, 15, 20]
    rows: List[Dict[str, Any]] = []
    for limit in limits:
        duty = check_duty_cycle(activities=chosen, starts=res.starts, max_ops_per_bucket=limit)
        rows.append(
            {
                "max_ops_per_bucket": limit,
                "worst_bucket_ops": duty.worst_bucket_ops,
                "duty_violated": int(duty.violated),
            }
        )

    with (OUT / "spacecraft_duty_cycle_experiment.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["max_ops_per_bucket", "worst_bucket_ops", "duty_violated"],
        )
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    experiment_battery_capacity()
    experiment_duty_cycle_limit()
    print("Spacecraft experiments written to outputs/validation/")


if __name__ == "__main__":
    main()

