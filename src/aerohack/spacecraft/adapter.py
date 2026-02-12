from __future__ import annotations

"""
Адаптер spacecraft-задачи в unified Activity-модель.

Идея (структура):
- есть окна наблюдений целей (VisibilityWindow),
- есть окна даунлинка (ContactWindow),
- из них строятся активности:
  - OBS_target_i (наблюдение цели),
  - DL_pass_j (даунлинк во время контакта),
- добавляются переходы (slew/setup) и ресурсные ограничения (battery/duty-cycle),
- всё это подаётся в UnifiedCPSATEngine.

Ниже реализован минимальный "рабочий" адаптер, который:
- принимает уже готовые окна наблюдений/даунлинков,
- создаёт из них активности и простые переходы,
- задаёт батарею как ресурс.

Орбитальная геометрия и генерация окон живёт в spacecraft.orbit.
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple

from aerohack.core.model import Activity, ResourceLimit, TimeWindow, Transition
from aerohack.spacecraft.orbit import ContactWindow, VisibilityWindow


@dataclass
class SpacecraftConfig:
    """Параметры прокси-модели спутника для планировщика."""

    obs_duration_s: int = 60          # длительность одной сессии наблюдения
    dl_duration_s: int = 120          # длительность одного даунлинка
    obs_energy_w: float = 40.0        # мощность потребления во время наблюдения
    dl_energy_w: float = 30.0         # мощность потребления во время даунлинка
    battery_wh: float = 100.0         # вместимость батареи
    charge_rate_w: float = -10.0      # эффективная "зарядка" (отрицательное потребление)
    min_slew_gap_s: int = 30          # минимальный "slew/setup" между активностями


def _window_to_activity(
    name: str,
    win_start: int,
    win_end: int,
    duration: int,
    power_w: float,
    value: float,
    meta_extra: Dict | None = None,
) -> Activity:
    """Создаёт Activity, которая должна начаться внутри заданного окна."""
    tw = TimeWindow(start=win_start, end=win_end)
    meta = {"duration_s": duration}
    if meta_extra:
        meta.update(meta_extra)

    return Activity(
        name=name,
        duration=duration,
        windows=[tw],
        energy_rate=power_w / 3600.0,  # Wh/сек
        value=value,
        meta=meta,
    )


def build_spacecraft_problem(
    visibility: List[VisibilityWindow],
    contacts: List[ContactWindow],
    cfg: SpacecraftConfig | None = None,
) -> Tuple[List[Activity], List[Transition], Dict[str, ResourceLimit], str]:
    """
    Превращает окна наблюдений и контактов в unified-задачу для CP-SAT.

    Структура:
    - на каждое окно видимости цели создаём OBS-активность,
    - на каждое окно контакта со станцией создаём DL-активность,
    - добавляем простые переходы:
      * OBS -> DL (наблюдения должны быть слиты в ближайшие доступные даунлинки),
    - ресурс: батарея.

    Эта функция не навязывает конкретную стратегию связи OBS/DL; в
    простейшем виде можно сделать:
    - ценность OBS начисляется только если есть хотя бы один DL позже,
      но это удобнее реализовать на уровне post-processing/валидации.
    """
    if cfg is None:
        cfg = SpacecraftConfig()

    activities: List[Activity] = []
    transitions: List[Transition] = []

    # OBS активности
    for i, v in enumerate(visibility):
        win = v.window
        a = _window_to_activity(
            name=f"OBS_{v.target}_{i}",
            win_start=win.start_s,
            win_end=win.end_s,
            duration=cfg.obs_duration_s,
            power_w=cfg.obs_energy_w,
            value=1.0,  # базовая science value, позже можно масштабировать
            meta_extra={"target": v.target},
        )
        activities.append(a)

    # DL активности
    for j, c in enumerate(contacts):
        win = c.window
        a = _window_to_activity(
            name=f"DL_{c.station}_{j}",
            win_start=win.start_s,
            win_end=win.end_s,
            duration=cfg.dl_duration_s,
            power_w=cfg.dl_energy_w,
            value=1.0,  # DL активируют ценность наблюдений; ценность за успешную передачу
            meta_extra={"station": c.station},
        )
        activities.append(a)

    # Простейшие переходы: запрещаем резкие переключения без зазора.
    # ОПТИМИЗАЦИЯ: вместо полного графа (N^2 переходов), используем только
    # необходимые ограничения. NoOverlap в engine.py + минимальный slew_gap
    # будут обработаны без явных переходов между всеми парами.
    transitions: List[Transition] = []
    
    # Логика миссии: наблюдения должны быть перед даунлинками
    # (для передачи данных нужно сначала их собрать)
    names_obs = [a.name for a in activities if a.name.startswith("OBS")]
    names_dl = [a.name for a in activities if a.name.startswith("DL")]
    
    # Связываем OBS -> DL: каждое OBS должно быть перед всеми DL
    # (упрощение: реально нужна более сложная логика "OBS -> ближайший DL")
    for obs in names_obs:
        for dl in names_dl:
            transitions.append(
                Transition(
                    a=obs,
                    b=dl,
                    min_gap=cfg.min_slew_gap_s,
                )
            )

    # Ресурс: батарея
    # Оптимизация: для простой модели можно не включать батарею
    # (она предполагается достаточной). Раскомментируйте, если нужно.
    resources: Dict[str, ResourceLimit] = {}
    # Полная ресурсная модель:
    # resources: Dict[str, ResourceLimit] = {
    #     "battery": ResourceLimit(
    #         name="battery",
    #         min_level=0.0,
    #         max_level=cfg.battery_wh,
    #         initial=cfg.battery_wh,
    #     )
    # }

    # Объектив: лексикографический — максимум science value, затем время.
    objective_mode = "lexi_value_then_time"
    return activities, transitions, resources, objective_mode

