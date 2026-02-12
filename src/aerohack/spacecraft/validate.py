from __future__ import annotations

"""
Простой валидатор для spacecraft:
- считает количество операций (OBS+DL) на "орбиту" (time bucket),
- даёт грубый proxy нарушения duty-cycle / max ops per orbit.

Пока без реальной орбиты: используем фиксированный период, согласованный
с `compute_visibility_windows` / `compute_contact_windows`.
"""

from dataclasses import dataclass
from typing import Iterable, List

from aerohack.core.model import Activity


@dataclass
class DutyCycleReport:
    bucket_duration_s: int
    max_ops_per_bucket: int
    worst_bucket_ops: int
    violated: bool


def check_duty_cycle(
    activities: Iterable[Activity],
    starts: dict[str, int],
    bucket_duration_s: int = 5400,
    max_ops_per_bucket: int = 10,
) -> DutyCycleReport:
    """
    Делит время на интервалы длиной `bucket_duration_s` и считает,
    сколько OBS/DL активностей попадает в каждый.
    """
    buckets: dict[int, int] = {}
    for a in activities:
        if not (a.name.startswith("OBS_") or a.name.startswith("DL_")):
            continue
        t = starts.get(a.name, 0)
        b = t // bucket_duration_s
        buckets[b] = buckets.get(b, 0) + 1

    worst = max(buckets.values(), default=0)
    violated = worst > max_ops_per_bucket
    return DutyCycleReport(
        bucket_duration_s=bucket_duration_s,
        max_ops_per_bucket=max_ops_per_bucket,
        worst_bucket_ops=worst,
        violated=violated,
    )

