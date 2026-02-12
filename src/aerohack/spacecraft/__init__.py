"""
Spacecraft-модуль.

Содержит:
- `orbit.py`: типы для орбиты, целей, станций и окон + интерфейсы
  `compute_visibility_windows` / `compute_contact_windows`,
- `adapter.py`: перевод окон наблюдений/контакта в unified-модель
  (`Activity`, `Transition`, `ResourceLimit`) под `UnifiedCPSATEngine`.

Симулятор и проверки ограничений можно добавить отдельно (например,
в модуле `sim.py`) поверх уже общей структуры.
"""


