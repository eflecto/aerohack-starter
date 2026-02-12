"""
Простейшие smoke-checks для ядра и доменов.

Не требует pytest: запускается как обычный скрипт:

    python -m validation.smoke_checks

Он:
- вызывает `run_all.main()` (end-to-end),
- проверяет, что ключевые файлы в `outputs/` созданы,
- делает базовые sanity-проверки по метрикам.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent

# Обеспечиваем доступ к пакету `aerohack` из `src/` при запуске как модуля.
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from run_all import main as run_all_main


OUT = ROOT / "outputs"


def _load(path: Path):
    return json.loads(path.read_text())


def run() -> None:
    print("Running end-to-end pipeline via run_all.main() ...")
    run_all_main()

    # Проверяем наличие ключевых артефактов
    required_files = [
        "aircraft_plan.json",
        "spacecraft_schedule.json",
        "summary.json",
    ]
    for name in required_files:
        p = OUT / name
        assert p.exists(), f"Expected output file missing: {p}"

    # Базовые sanity-проверки на метрики
    aircraft = _load(OUT / "aircraft_plan.json")
    space = _load(OUT / "spacecraft_schedule.json")

    a_metrics = aircraft.get("metrics", {})
    s_metrics = space.get("metrics", {})

    assert a_metrics.get("total_time_s", 0) >= 0
    assert a_metrics.get("total_energy_wh", 0) >= 0
    assert s_metrics.get("num_obs", 0) >= 0
    assert s_metrics.get("num_dl", 0) >= 0

    print("Smoke checks passed.")


if __name__ == "__main__":
    run()

