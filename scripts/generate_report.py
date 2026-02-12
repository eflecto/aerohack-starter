"""
Грубый генератор отчёта на основе шаблона и сгенерированных метрик.

Он:
- читает `outputs/aircraft_plan.json` и `outputs/spacecraft_schedule.json`,
- подставляет ключевые числа в `report_template.md`,
- сохраняет собранный Markdown в `outputs/report_generated.md`.

Преобразование Markdown -> PDF оставлено на пользователя
(`pandoc`, VSCode, Typst и т.п.).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "outputs"
TEMPLATE_PATH = ROOT / "outputs" / "data" / "data" / "report" / "report_template.md"


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def main() -> None:
    aircraft = _load_json(OUT_DIR / "aircraft_plan.json")
    space = _load_json(OUT_DIR / "spacecraft_schedule.json")

    a_metrics = aircraft.get("metrics", {})
    a_mc = aircraft.get("monte_carlo", {})
    s_metrics = space.get("metrics", {})

    # Значения по умолчанию, если что-то не найдено
    def g(d: Dict[str, Any], key: str, default: Any = "N/A") -> Any:
        return d.get(key, default)

    context = {
        "A_TOTAL_TIME_S": g(a_metrics, "total_time_s"),
        "A_TOTAL_ENERGY_WH": g(a_metrics, "total_energy_wh"),
        "A_MIN_BATTERY_WH": g(a_metrics, "min_battery_wh"),
        "A_MC_SUCCESS": g(a_mc, "success_rate"),
        "S_TOTAL_VALUE": g(s_metrics, "total_value"),
        "S_DELIVERED_VALUE": g(s_metrics, "delivered_value_proxy"),
        "S_NUM_OBS": g(s_metrics, "num_obs"),
        "S_NUM_DL": g(s_metrics, "num_dl"),
        "S_UNIQUE_TARGETS": g(s_metrics, "unique_targets_observed"),
    }

    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    # Простая подстановка плейсхолдеров вида {{KEY}}
    for key, value in context.items():
        template = template.replace(f"{{{{{key}}}}}", str(value))

    out_md = OUT_DIR / "report_generated.md"
    out_md.write_text(template, encoding="utf-8")
    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()

