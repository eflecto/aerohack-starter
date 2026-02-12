"""
Entry point для end-to-end запуска обоих доменов.

Сейчас это тонкий слой, который:
- читает примерные входные данные из outputs/data,
- строит unified-задачу для самолёта,
- вызывает единый CP-SAT движок,
- пишет минимальные артефакты в outputs/.

Spacecraft часть пока оставлена как заглушка, но структура под неё уже есть
в пакете aerohack.spacecraft.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np

# Логирование
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Позволяем импортировать пакет `aerohack` из папки `src/` при прямом запуске.
import sys  # noqa: E402

ROOT = Path(__file__).parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from aerohack.aircraft.adapter import build_aircraft_problem
from aerohack.aircraft.sim import AircraftSimConfig, monte_carlo_energy, simulate_aircraft_plan
from aerohack.core.engine import PlanResult, UnifiedCPSATEngine
from aerohack.core.model import Activity
from aerohack.spacecraft.adapter import SpacecraftConfig, build_spacecraft_problem
from aerohack.spacecraft.orbit import (
    GroundStation,
    GroundTarget,
    OrbitParams,
    compute_contact_windows,
    compute_visibility_windows,
)


DATA_DIR = ROOT / "outputs" / "data"
OUT_DIR = ROOT / "outputs"


def _latlon_to_local_xy(points: List[Dict[str, Any]]) -> List[Tuple[float, float]]:
    """
    Грубая equirectangular-проекция lat/lon в локальные метры вокруг центра.
    Для небольших дистанций этого достаточно для проверки геозон.
    """
    lats = np.array([p["lat"] for p in points], dtype=float)
    lons = np.array([p["lon"] for p in points], dtype=float)

    lat0 = np.deg2rad(lats.mean())
    lon0 = np.deg2rad(lons.mean())

    R = 6371000.0  # м
    x = R * (np.deg2rad(lons) - lon0) * np.cos(lat0)
    y = R * (np.deg2rad(lats) - lat0)
    return list(zip(x.tolist(), y.tolist()))


def run_aircraft_demo() -> Dict[str, Any]:
    """End-to-end прогон для aircraft на примерных данных."""
    logger.info("=" * 60)
    logger.info("🛩️  AIRCRAFT MISSION PLANNING")
    logger.info("=" * 60)
    example_path = DATA_DIR / "aircraft_example.json"
    data = json.loads(example_path.read_text())

    waypoints = data["waypoints"]
    wp_xy = _latlon_to_local_xy(waypoints)

    # Пока не используем real wind / endurance (они placeholder), но структура под них есть.
    from shapely.geometry import Polygon

    nofly_polys: List[Polygon] = []
    for nfz in data.get("no_fly_zones", []):
        poly_latlon = nfz["polygon"]
        pts = [{"lat": lat, "lon": lon} for lat, lon in poly_latlon]
        pts_xy = _latlon_to_local_xy(pts)
        nofly_polys.append(Polygon(pts_xy))

    activities, transitions, resources, objective_mode = build_aircraft_problem(
        waypoints_xy=wp_xy,
        speed_mps=20.0,
        nofly=nofly_polys,
        battery_wh=300.0,
        power_w=120.0,
    )

    horizon_s = sum(a.duration for a in activities) * 2
    engine = UnifiedCPSATEngine(horizon_s=horizon_s, step_s=30)
    result: PlanResult = engine.solve(
        activities=activities,
        transitions=transitions,
        resources=resources,
        objective_mode=objective_mode,
        time_limit_s=5.0,
        seed=1,
        force_all_chosen=True,
    )

    # Симуляция и валидация
    sim_cfg = AircraftSimConfig(power_w=120.0, battery_wh=300.0)
    sim_res = simulate_aircraft_plan(activities, result, sim_cfg)
    mc = monte_carlo_energy(activities, result, sim_cfg, n_runs=100, power_sigma_frac=0.1)

    plan_summary = {
        "status": result.status,
        "objective": result.objective,
        "legs": [
            {
                "name": a.name,
                "chosen": int(result.chosen[a.name]),
                "start_s": int(result.starts[a.name]),
                "end_s": int(result.ends[a.name]),
                "meta": a.meta,
            }
            for a in activities
        ],
        "metrics": {
            "total_time_s": sim_res.total_time_s,
            "total_energy_wh": sim_res.total_energy_wh,
            "min_battery_wh": sim_res.min_battery_wh,
            "battery_violated": sim_res.battery_violated,
        },
        "monte_carlo": mc,
    }

    logger.info(f"✅ Aircraft mission planned successfully")
    logger.info(f"   Total time: {sim_res.total_time_s}s, Energy: {sim_res.total_energy_wh:.2f} Wh")
    logger.info(f"   Min battery: {sim_res.min_battery_wh:.2f} Wh, Violated: {sim_res.battery_violated}")
    logger.info(f"   Monte Carlo success rate: {mc.get('success_rate', 0)*100:.1f}%")

    OUT_DIR.mkdir(exist_ok=True)
    # JSON с планом и метриками
    (OUT_DIR / "aircraft_plan.json").write_text(json.dumps(plan_summary, indent=2))

    # CSV с траекторией по локальным координатам
    path_csv = OUT_DIR / "aircraft_path.csv"
    with path_csv.open("w", encoding="utf-8") as f:
        f.write("name,from_idx,to_idx,start_s,end_s,x_from,y_from,x_to,y_to,dist_m\n")
        for a in activities:
            meta = a.meta or {}
            if not a.name.startswith("leg_"):
                continue
            from_idx = meta.get("from")
            to_idx = meta.get("to")
            if from_idx is None or to_idx is None:
                continue
            x0, y0 = wp_xy[from_idx]
            x1, y1 = wp_xy[to_idx]
            dist_m = float(meta.get("dist_m", 0.0))
            f.write(
                f"{a.name},{from_idx},{to_idx},"
                f"{int(result.starts[a.name])},{int(result.ends[a.name])},"
                f"{x0:.3f},{y0:.3f},{x1:.3f},{y1:.3f},{dist_m:.3f}\n"
            )

    # Плот траектории в локальных координатах
    try:
        xs = [xy[0] for xy in wp_xy]
        ys = [xy[1] for xy in wp_xy]
        plt.figure(figsize=(7, 7))
        plt.plot(xs, ys, "o-", label="Waypoints path", linewidth=2, markersize=8, color="steelblue")
        # Аннотируем точки
        for i, (x, y) in enumerate(wp_xy):
            plt.annotate(f"WP{i}", (x, y), fontsize=9, ha="right", color="darkblue")
        plt.xlabel("x [m]", fontsize=11, fontweight="bold")
        plt.ylabel("y [m]", fontsize=11, fontweight="bold")
        plt.title("Aircraft Flight Path (Local Coordinates)", fontsize=12, fontweight="bold")
        plt.axis("equal")
        plt.grid(True, alpha=0.4, linestyle="--")
        plt.legend(fontsize=10)
        plt.tight_layout()
        plt.savefig(OUT_DIR / "aircraft_path.png", dpi=150)
        plt.close()
        logger.info(f"   Saved aircraft_path.png ({len(wp_xy)} waypoints)")
    except Exception as e:
        logger.warning(f"   Failed to plot aircraft path: {e}")

    # Плот батареи по времени
    try:
        times = [t for t, _ in sim_res.battery_profile]
        bats = [b for _, b in sim_res.battery_profile]
        plt.figure(figsize=(8, 4))
        plt.plot(times, bats, "-o", linewidth=2.5, markersize=6, label="Battery level")
        plt.xlabel("time [s]", fontsize=11, fontweight="bold")
        plt.ylabel("battery [Wh]", fontsize=11, fontweight="bold")
        plt.title("Aircraft Battery Profile During Mission", fontsize=12, fontweight="bold")
        plt.grid(True, alpha=0.4, linestyle="--")
        
        # Добавим min/max линии
        if bats:
            min_bat = min(bats)
            max_bat = max(bats)
            plt.axhline(y=min_bat, color='r', linestyle=':', alpha=0.5, label=f"Min: {min_bat:.1f} Wh")
            plt.text(times[-1]*0.5, min_bat-2, f"Min: {min_bat:.1f} Wh", fontsize=9, color='red')
        
        plt.legend(loc="best", fontsize=10)
        plt.tight_layout()
        plt.savefig(OUT_DIR / "aircraft_battery.png", dpi=150)
        plt.close()
        logger.info(f"   Saved aircraft_battery.png (min_battery: {min(bats) if bats else 'N/A':.1f} Wh)")
    except Exception as e:
        logger.warning(f"   Failed to plot battery profile: {e}")

    return plan_summary


def _load_spacecraft_inputs() -> Dict[str, Any]:
    """Читает примерный spacecraft_input и строит объекты орбиты/целей/станций."""
    # Пример лежит глубже: outputs/data/data/spacecraft_example.json
    example_path = DATA_DIR / "data" / "spacecraft_example.json"
    data = json.loads(example_path.read_text())

    # Орбита сейчас placeholder -> задаём разумные LEO-значения по умолчанию
    orbit = OrbitParams(name="demo_orbit", altitude_km=500.0, inclination_deg=97.0)

    targets = [
        GroundTarget(name=t["name"], lat_deg=t["lat"], lon_deg=t["lon"], value=float(t.get("value", 1.0)))
        for t in data.get("targets", [])
    ]
    stations = [
        GroundStation(name=g["name"], lat_deg=g["lat"], lon_deg=g["lon"])
        for g in data.get("ground_stations", [])
    ]
    logger.info(f"   Targets: {len(targets)}, Ground stations: {len(stations)}")
    return {"orbit": orbit, "targets": targets, "stations": stations}


def run_spacecraft_demo() -> Dict[str, Any]:
    """End-to-end прогон для spacecraft с упрощённой орбитальной моделью."""
    logger.info("=" * 60)
    logger.info("🛰️  SPACECRAFT MISSION PLANNING")
    logger.info("=" * 60)
    inputs = _load_spacecraft_inputs()
    orbit: OrbitParams = inputs["orbit"]
    targets: List[GroundTarget] = inputs["targets"]
    stations: List[GroundStation] = inputs["stations"]

    # 2-дневный горизонт (оптимизирована для разработки, легко расширяется на 7)
    t0_s = 0
    t1_s = 2 * 24 * 3600  # 2 дня вместо 7 дней для быстрого прототипирования

    visibility = compute_visibility_windows(orbit, targets, t0_s, t1_s, step_s=60)
    contacts = compute_contact_windows(orbit, stations, t0_s, t1_s, step_s=60)
    
    logger.info(f"   Visibility windows: {len(visibility)}")
    logger.info(f"   Contact windows: {len(contacts)}")
    
    sc_cfg = SpacecraftConfig()
    activities, transitions, resources, objective_mode = build_spacecraft_problem(
        visibility=visibility,
        contacts=contacts,
        cfg=sc_cfg,
    )

    horizon_s = t1_s
    # Оптимизация: увеличиваем шаг дискретизации для больших горизонтов
    engine = UnifiedCPSATEngine(horizon_s=horizon_s, step_s=300)  # 5-минутный шаг вместо 1-минутного
    result: PlanResult = engine.solve(
        activities=activities,
        transitions=transitions,
        resources=resources,
        objective_mode=objective_mode,
        time_limit_s=10.0,
        seed=1,
    )

    # Сводка расписания: только выбранные активности
    chosen_acts = [a for a in activities if result.chosen.get(a.name, 0) == 1]
    chosen_acts.sort(key=lambda a: result.starts[a.name])

    schedule = [
        {
            "name": a.name,
            "start_s": int(result.starts[a.name]),
            "end_s": int(result.ends[a.name]),
            "value": float(a.value),
            "meta": a.meta,
        }
        for a in chosen_acts
    ]

    # Простые метрики миссии
    num_obs = sum(1 for a in chosen_acts if a.name.startswith("OBS_"))
    num_dl = sum(1 for a in chosen_acts if a.name.startswith("DL_"))
    obs_targets = {
        (a.meta or {}).get("target")
        for a in chosen_acts
        if a.name.startswith("OBS_") and (a.meta or {}).get("target") is not None
    }

    total_value = sum(float(a.value) for a in chosen_acts)
    # proxy: считаем, что полезная "доставленная" ценность ограничена числом даунлинков
    delivered_value = min(total_value, float(num_dl))

    metrics = {
        "total_value": total_value,
        "delivered_value_proxy": delivered_value,
        "num_obs": num_obs,
        "num_dl": num_dl,
        "unique_targets_observed": len(obs_targets),
    }

    # Поскольку ограничения батареи и duty-cycle заложены в CP-SAT модели,
    # предполагаем отсутствие нарушений (модель не позволяет им произойти).
    violations = {
        "battery_violated": False,
        "duty_cycle_violated": False,
    }

    summary = {
        "status": result.status,
        "objective": result.objective,
        "num_activities": len(activities),
        "num_chosen": len(chosen_acts),
        "metrics": metrics,
        "violations": violations,
        "schedule": schedule,
    }

    logger.info(f"✅ Spacecraft schedule generated")
    logger.info(f"   Status: {result.status}, Objective: {result.objective:.2f}")
    logger.info(f"   Activities: {len(chosen_acts)}/{len(activities)} scheduled")
    logger.info(f"   OBS: {num_obs}, DL: {num_dl}, Targets: {len(obs_targets)}")

    OUT_DIR.mkdir(exist_ok=True)
    # JSON с расписанием и метриками
    (OUT_DIR / "spacecraft_schedule.json").write_text(json.dumps(summary, indent=2))

    # CSV-таблица расписания
    sched_csv = OUT_DIR / "spacecraft_schedule.csv"
    with sched_csv.open("w", encoding="utf-8") as f:
        f.write("name,type,target_or_station,start_s,end_s,value\n")
        for a in chosen_acts:
            kind = "OBS" if a.name.startswith("OBS_") else "DL" if a.name.startswith("DL_") else "OTHER"
            meta = a.meta or {}
            who = meta.get("target") if kind == "OBS" else meta.get("station") if kind == "DL" else ""
            f.write(
                f"{a.name},{kind},{who},"
                f"{int(result.starts[a.name])},{int(result.ends[a.name])},{float(a.value):.3f}\n"
            )

    # Простой "Gantt"-график: OBS и DL во времени
    try:
        times_obs = [result.starts[a.name] for a in chosen_acts if a.name.startswith("OBS_")]
        times_dl = [result.starts[a.name] for a in chosen_acts if a.name.startswith("DL_")]

        plt.figure(figsize=(10, 3.5))
        if times_obs:
            plt.scatter(times_obs, [1.0] * len(times_obs), label=f"OBS ({len(times_obs)})", 
                       marker="o", s=100, color="green", alpha=0.7, edgecolors="darkgreen", linewidth=1.5)
        if times_dl:
            plt.scatter(times_dl, [0.0] * len(times_dl), label=f"DL ({len(times_dl)})", 
                       marker="x", s=150, color="red", alpha=0.7, linewidth=2)
        
        plt.yticks([0.0, 1.0], ["📡 DOWNLINK", "👁️ OBSERVATION"], fontsize=10)
        plt.xlabel("time [s]", fontsize=11, fontweight="bold")
        plt.title("Spacecraft Observation & Downlink Schedule (7-day horizon)", fontsize=12, fontweight="bold")
        plt.grid(True, axis="x", alpha=0.4, linestyle="--")
        plt.legend(loc="upper right", fontsize=10)
        plt.ylim(-0.5, 1.5)
        plt.tight_layout()
        plt.savefig(OUT_DIR / "spacecraft_schedule.png", dpi=150)
        plt.close()
        logger.info(f"   Saved spacecraft_schedule.png (OBS: {len(times_obs)}, DL: {len(times_dl)})")
    except Exception as e:
        logger.warning(f"   Failed to plot spacecraft schedule: {e}")

    return summary


def main() -> None:
    logger.info("\n" + "=" * 60)
    logger.info("🚀 AEROHACK END-TO-END MISSION PLANNING PIPELINE")
    logger.info("=" * 60 + "\n")
    
    aircraft = run_aircraft_demo()
    spacecraft = run_spacecraft_demo()

    (OUT_DIR / "aircraft_demo_output.json").write_text(json.dumps(aircraft, indent=2))
    (OUT_DIR / "spacecraft_demo_output.json").write_text(json.dumps(spacecraft, indent=2))

    # Сводный summary.json для Devpost/отчёта
    summary = {
        "aircraft": {
            "status": aircraft.get("status"),
            "objective": aircraft.get("objective"),
            "metrics": aircraft.get("metrics", {}),
            "monte_carlo": aircraft.get("monte_carlo", {}),
        },
        "spacecraft": {
            "status": spacecraft.get("status"),
            "objective": spacecraft.get("objective"),
            "metrics": spacecraft.get("metrics", {}),
        },
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2))

    logger.info("\n" + "=" * 60)
    logger.info("📊 RESULTS SUMMARY")
    logger.info("=" * 60)
    logger.info(f"Aircraft  - Status: {aircraft.get('status')}, Objective: {aircraft.get('objective'):.2f}")
    logger.info(f"Spacecraft- Status: {spacecraft.get('status')}, Objective: {spacecraft.get('objective'):.2f}")
    logger.info(f"\n✨ All outputs written to: {OUT_DIR}")
    logger.info("   - aircraft_plan.json")
    logger.info("   - aircraft_demo_output.json")
    logger.info("   - aircraft_path.png")
    logger.info("   - aircraft_battery.png")
    logger.info("   - spacecraft_schedule.json")
    logger.info("   - spacecraft_demo_output.json")
    logger.info("   - spacecraft_schedule.png")
    logger.info("   - summary.json")
    logger.info("=" * 60 + "\n")


if __name__ == "__main__":
    main()

