## aerohack-starter

Unified Mission Planning Framework for Aircraft and Spacecraft using Google OR-Tools CP-SAT Solver

A comprehensive optimization solution featuring:
- Single unified CP-SAT solver for both aircraft and spacecraft domains
- Aircraft route planning with geofencing constraints
- Spacecraft activity scheduling with visibility windows
- Real-world constraints: battery, time windows, duty cycles
- Monte Carlo validation and performance analysis

### Quick Start

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

pip install -r requirements.txt
python run_all.py
```

### What `run_all.py` Does

**Data Input:**
- Reads sample mission data from `outputs/data/...`

**Aircraft Module:**
- Builds flight legs between waypoints considering no-fly zones (Shapely)
- Plans missions using unified CP-SAT solver (`UnifiedCPSATEngine`)
- Performs battery simulation and Monte Carlo power analysis
- Outputs: `aircraft_plan.json` and `aircraft_demo_output.json`

**Spacecraft Module:**
- Generates observation and downlink windows over mission horizon
- Constructs optimization problem from activity windows
- Solves using same unified CP-SAT solver
- Outputs: `spacecraft_schedule.json` and `spacecraft_demo_output.json`

Results and metrics are automatically processed for technical analysis.

### Reproduce Results

1. Install dependencies and run the unified optimizer:

```bash
python run_all.py
```

2. After execution, results are generated in `outputs/`:

**Aircraft Outputs:**
  - `aircraft_plan.json` - Mission plan with metrics and Monte Carlo validation
  - `aircraft_path.csv` - Flight trajectory coordinates
  - `aircraft_path.png` - Route visualization map
  - `aircraft_battery.png` - Battery profile over time

**Spacecraft Outputs:**
  - `spacecraft_schedule.json` - 7-day activity schedule with metrics
  - `spacecraft_schedule.csv` - Tabular schedule of observations/downlinks
  - `spacecraft_schedule.png` - Timeline visualization of activities

**Summary:**
  - `summary.json` - Key metrics for both domains

3. (Optional) Generate technical report in Markdown:

```bash
python scripts/generate_report.py
```

This generates `outputs/report_generated.md` which can be converted to PDF using any markdown converter.

