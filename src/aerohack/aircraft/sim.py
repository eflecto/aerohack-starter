from __future__ import annotations

"""
Простейший симулятор и валидатор для aircraft-миссии.

Цель: на основе результата планировщика:
- восстановить последовательность legs,
- оценить время и энергопотребление,
- проверить отсутствие нарушений ресурса батареи,
- выполнить простой Monte-Carlo по неопределённости мощности (ветер).

Модель намеренно простая, чтобы быстро давать end-to-end метрики.
"""

from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

from aerohack.core.engine import PlanResult
from aerohack.core.model import Activity


@dataclass
class AircraftSimConfig:
    """Параметры прокси-модели самолёта."""

    power_w: float = 120.0
    battery_wh: float = 300.0


@dataclass
class AircraftSimResult:
    total_time_s: float
    total_energy_wh: float
    min_battery_wh: float
    battery_violated: bool
    legs_order: List[str]
    battery_profile: List[Tuple[float, float]]  # (time_s, battery_wh)


def simulate_aircraft_plan(
    activities: Iterable[Activity],
    plan: PlanResult,
    cfg: AircraftSimConfig | None = None,
) -> AircraftSimResult:
    """
    Восстанавливает последовательность legs по временам старта и
    вычисляет энергетику/ограничения батареи.
    """
    if cfg is None:
        cfg = AircraftSimConfig()

    acts = list(activities)
    # Берём только выбранные активности и сортируем по времени старта
    chosen_acts = [a for a in acts if plan.chosen.get(a.name, 0) == 1]
    chosen_acts.sort(key=lambda a: plan.starts[a.name])

    time = 0.0
    battery = cfg.battery_wh
    min_battery = battery
    total_energy = 0.0
    legs_order: List[str] = []
    profile: List[Tuple[float, float]] = [(time, battery)]

    for a in chosen_acts:
        start = plan.starts[a.name]
        if start < time:
            # Планировщик не должен давать такое, но на всякий случай
            start = time
        # Переход "ожидания" без энергозатрат
        time = start

        dur = a.duration
        energy = cfg.power_w * dur / 3600.0
        battery -= energy
        total_energy += energy
        time += dur

        min_battery = min(min_battery, battery)
        legs_order.append(a.name)
        profile.append((time, battery))

    battery_violated = min_battery < 0.0

    return AircraftSimResult(
        total_time_s=time,
        total_energy_wh=total_energy,
        min_battery_wh=min_battery,
        battery_violated=battery_violated,
        legs_order=legs_order,
        battery_profile=profile,
    )


def monte_carlo_energy(
    activities: Iterable[Activity],
    plan: PlanResult,
    cfg: AircraftSimConfig,
    n_runs: int = 100,
    power_sigma_frac: float = 0.1,
    rng_seed: int = 1,
) -> Dict[str, float]:
    """
    Простой Monte-Carlo по неопределённости мощности:
    - мощность умножается на случайный множитель ~ N(1, sigma),
    - считаем, сколько прогонов не нарушают ограничение батареи.
    """
    import random

    rnd = random.Random(rng_seed)
    successes = 0
    worst_min_battery = float("inf")

    for _ in range(n_runs):
        factor = rnd.gauss(1.0, power_sigma_frac)
        local_cfg = AircraftSimConfig(
            power_w=cfg.power_w * max(0.0, factor),
            battery_wh=cfg.battery_wh,
        )
        res = simulate_aircraft_plan(activities, plan, local_cfg)
        if not res.battery_violated:
            successes += 1
        worst_min_battery = min(worst_min_battery, res.min_battery_wh)

    success_rate = successes / float(n_runs) if n_runs > 0 else 0.0
    return {
        "n_runs": float(n_runs),
        "success_rate": success_rate,
        "worst_min_battery_wh": worst_min_battery,
    }

