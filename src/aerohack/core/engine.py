from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List
import logging

from ortools.sat.python import cp_model

from .model import Activity, ResourceLimit, TimeWindow, Transition

logger = logging.getLogger(__name__)


@dataclass
class PlanResult:
    """Результат работы единого планировщика."""

    starts: Dict[str, int]
    ends: Dict[str, int]
    chosen: Dict[str, int]
    objective: float
    status: str


class UnifiedCPSATEngine:
    """
    Единый CP-SAT движок для обоих доменов.

    Работает с:
    - optional activities
    - временными окнами
    - переходами (precedence)
    - простой ресурсной огибающей (например, батарея)
    """

    def __init__(self, horizon_s: int, step_s: int = 30):
        self.horizon_s = horizon_s
        self.step_s = step_s

    def solve(
        self,
        activities: List[Activity],
        transitions: List[Transition],
        resources: Dict[str, ResourceLimit],
        objective_mode: str,
        time_limit_s: float = 15.0,
        seed: int = 1,
        force_all_chosen: bool = False,
    ) -> PlanResult:
        logger.info(f"🚀 Starting CP-SAT solve with {len(activities)} activities, {len(transitions)} transitions")
        logger.info(f"   Horizon: {self.horizon_s}s, step: {self.step_s}s, timeout: {time_limit_s}s")
        m = cp_model.CpModel()
        acts = {a.name: a for a in activities}

        # Переменные
        start: Dict[str, cp_model.IntVar] = {}
        end: Dict[str, cp_model.IntVar] = {}
        chosen: Dict[str, cp_model.BoolVar] = {}
        interval: Dict[str, cp_model.IntervalVar] = {}

        for a in activities:
            chosen[a.name] = m.NewBoolVar(f"ch_{a.name}")
            start[a.name] = m.NewIntVar(0, self.horizon_s, f"st_{a.name}")
            end[a.name] = m.NewIntVar(0, self.horizon_s, f"en_{a.name}")

            # Если выбрана, конец = начало + длительность
            m.Add(end[a.name] == start[a.name] + a.duration).OnlyEnforceIf(chosen[a.name])
            # Если не выбрана — держим времена в нуле (чистота модели)
            m.Add(start[a.name] == 0).OnlyEnforceIf(chosen[a.name].Not())
            m.Add(end[a.name] == 0).OnlyEnforceIf(chosen[a.name].Not())

            interval[a.name] = m.NewOptionalIntervalVar(
                start[a.name], a.duration, end[a.name], chosen[a.name], f"iv_{a.name}"
            )

            # Временные окна: начало должно попасть хотя бы в одно
            if a.windows:
                w_bools: List[cp_model.BoolVar] = []
                for i, w in enumerate(a.windows):
                    b = m.NewBoolVar(f"win_{a.name}_{i}")
                    w_bools.append(b)
                    m.Add(start[a.name] >= w.start).OnlyEnforceIf(b)
                    m.Add(start[a.name] < w.end).OnlyEnforceIf(b)
                    m.Add(b <= chosen[a.name])
                m.Add(sum(w_bools) >= 1).OnlyEnforceIf(chosen[a.name])

            # Опция: принудительно выбираем все активности (например, все legs для aircraft).
            if force_all_chosen:
                m.Add(chosen[a.name] == 1)

        # Базовое ограничение «один аппарат/радио»: активности не перекрываются.
        # При необходимости можно расширить на несколько ресурсов с отдельными NoOverlap.
        m.AddNoOverlap([interval[a.name] for a in activities])

        # Переходы / precedence
        for tr in transitions:
            if tr.a in acts and tr.b in acts:
                m.Add(start[tr.b] >= end[tr.a] + tr.min_gap).OnlyEnforceIf(
                    [chosen[tr.a], chosen[tr.b]]
                )

        # Простейшая ресурсная модель: дискретизируем время и считаем энергию.
        for rname, rlim in resources.items():
            level: List[cp_model.IntVar] = []
            T = self.horizon_s // self.step_s + 1
            lo = int(rlim.min_level * 1000)
            hi = int(rlim.max_level * 1000)

            for t in range(T):
                level.append(m.NewIntVar(lo, hi, f"{rname}_{t}"))

            m.Add(level[0] == int(rlim.initial * 1000))

            for t in range(1, T):
                delta_terms: List[cp_model.IntVar] = []
                t0 = (t - 1) * self.step_s
                t1 = t * self.step_s
                for a in activities:
                    in_bucket = m.NewBoolVar(f"b_{a.name}_{t}")
                    m.Add(start[a.name] >= t0).OnlyEnforceIf(in_bucket)
                    m.Add(start[a.name] < t1).OnlyEnforceIf(in_bucket)
                    m.Add(in_bucket <= chosen[a.name])

                    e = int(a.energy_rate * a.duration * 1000)
                    # Использует AddElement для правильного вычисления e * in_bucket
                    delta_var = m.NewIntVar(0, e, f"delta_{a.name}_{t}")
                    m.Add(delta_var == e).OnlyEnforceIf(in_bucket)
                    m.Add(delta_var == 0).OnlyEnforceIf(in_bucket.Not())
                    delta_terms.append(delta_var)

                m.Add(level[t] == level[t - 1] - sum(delta_terms))

        # Целевая функция
        if objective_mode == "min_end_time":
            makespan = m.NewIntVar(0, self.horizon_s, "makespan")
            m.AddMaxEquality(makespan, [end[a.name] for a in activities])
            m.Minimize(makespan)
        elif objective_mode == "max_value":
            m.Maximize(sum(int(acts[n].value * 1000) * chosen[n] for n in acts))
        elif objective_mode == "lexi_value_then_time":
            makespan = m.NewIntVar(0, self.horizon_s, "makespan")
            m.AddMaxEquality(makespan, [end[a.name] for a in activities])
            m.Maximize(
                sum(int(acts[n].value * 1000) * chosen[n] for n in acts) * 10_000_000
                - makespan
            )
        else:
            raise ValueError(f"Unknown objective_mode: {objective_mode}")

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit_s
        solver.parameters.random_seed = seed
        solver.parameters.num_search_workers = 8

        logger.info(f"   Solving with objective: {objective_mode}...")
        status = solver.Solve(m)
        status_name = solver.StatusName(status)
        
        logger.info(f"✅ Solver finished with status: {status_name}")
        logger.info(f"   Objective value: {solver.ObjectiveValue():.2f}")

        starts = {n: int(solver.Value(start[n])) for n in acts}
        ends = {n: int(solver.Value(end[n])) for n in acts}
        ch = {n: int(solver.Value(chosen[n])) for n in acts}
        
        num_chosen = sum(ch.values())
        logger.info(f"   Activities chosen: {num_chosen}/{len(activities)}")

        obj = solver.ObjectiveValue()
        return PlanResult(starts=starts, ends=ends, chosen=ch, objective=obj, status=status_name)

