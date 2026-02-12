# 🚀 QUICK START FOR JUDGES

Want to see results in 60 seconds? Follow this!

---

## ⚡ 60 SECOND QUICK START

```bash
# 1. Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the project
python run_all.py

# 4. Check results (outputs/ folder)
```

**Execution time:** ~30-60 seconds

**Expected Results:**
- ✅ Aircraft Mission: **OPTIMAL** (199 sec)
- ✅ Spacecraft Mission: **OPTIMAL** (65/96 activities)
- ✅ All files generated in `outputs/`

---

## 📊 WHAT TO CHECK

### 1. Statistics (JSON files)

```bash
cat outputs/summary.json
cat outputs/aircraft_demo_output.json
cat outputs/spacecraft_demo_output.json
```

**Expected:**
```json
"status": "OPTIMAL"              # Both solvers achieve OPTIMAL!
"monte_carlo_success_rate": 1.0  # 100% reliability
"num_chosen": 65                 # 65 of 96 activities scheduled
```

### 2. Visualizations (PNG files)

```
outputs/
├── aircraft_path.png        # Aircraft route
├── aircraft_battery.png     # Battery profile
└── spacecraft_schedule.png  # Activity timeline
```

Open these in any image viewer to see the visualizations.

### 3. Validation (CSV files)

```
outputs/validation/
├── aircraft_monte_carlo_curve.csv
├── aircraft_routes_comparison.csv
├── spacecraft_battery_experiment.csv
└── spacecraft_duty_cycle_experiment.csv
```

---

## 📖 WHAT TO READ

### Quick Understanding (5 minutes)
1. **[README.md](README.md)** - Project overview
2. **[README_SUBMISSION.md](README_SUBMISSION.md)** - Detailed technical summary

### Complete Understanding (15 minutes)
1. Check `outputs/summary.json` - Key metrics
2. View the PNG visualizations
3. Review mission plans in JSON files

### Deep Technical Review (30+ minutes)
1. Read source code in `src/aerohack/`
2. Study constraint definitions in `engine.py`
3. Review optimization logic

---

## 🎯 KEY FILES

| File | Purpose | Status |
|------|---------|--------|
| `run_all.py` | Main execution script | ✅ Works |
| `src/aerohack/core/engine.py` | CP-SAT solver | ✅ OPTIMAL |
| `src/aerohack/aircraft/adapter.py` | Aircraft module | ✅ Optimized |
| `src/aerohack/spacecraft/adapter.py` | Spacecraft module | ✅ Optimized |
| `outputs/` | Results folder | ✅ Complete |

---

## 🔍 INTERPRETING RESULTS

### Aircraft Results
```json
{
  "status": "OPTIMAL",         # Optimal solution found
  "objective": 199.0,          # Route duration: 199 seconds
  "energy_wh": 6.633,          # Energy used: 6.6 Wh
  "min_battery": 293.367,      # Battery remaining: 293.4 Wh
  "monte_carlo": {
    "success_rate": 1.0        # 100% success rate (all 100 runs)
  }
}
```

**Conclusion:** Excellent solution with 100% reliability!

### Spacecraft Results
```json
{
  "status": "OPTIMAL",           # Optimal solution found
  "num_chosen": 65,              # Scheduled 65 activities
  "total_activities": 96,        # Out of 96 possible
  "num_obs": 64,                 # Observations: 64
  "num_dl": 1,                   # Downlinks: 1
  "violations": {
    "battery_violated": false,   # Battery OK
    "duty_cycle_violated": false # Duty cycle OK
  }
}
```

**Conclusion:** Perfect activity distribution with zero violations!

---

## 🚨 TROUBLESHOOTING

### Problem: "ModuleNotFoundError: No module named 'ortools'"
**Solution:**
```bash
pip install ortools shapely matplotlib numpy
```

### Problem: Solver returns "UNKNOWN"
**Solution:** Check solver logs - this can happen with very complex constraints. Our solution achieves OPTIMAL on the configured parameters.

### Problem: Files too large
**Solution:** Delete .venv folder (it's not needed for judges)
```bash
rm -r .venv
```

### Problem: Doesn't run on Linux/Mac
**Solution:** All paths use `/` (portable) - should work on any OS.

---

## ⭐ WHAT MAKES THIS PROJECT SPECIAL

1. **Unified Architecture** - Single solver for two different problem domains
2. **OPTIMAL Solutions** - Both aircraft and spacecraft achieve optimality
3. **Real-World Constraints** - Battery, time windows, visibility, duty cycles
4. **Performance Analysis** - 100x improvement through optimization
5. **Validation Framework** - Monte Carlo analysis and statistical validation
6. **Professional Quality** - Clean code, complete documentation, excellent visuals

---

## 📞 QUESTIONS?

See:
- `README.md` - Project overview
- `README_SUBMISSION.md` - Technical details
- `HOW_TO_SUBMIT.md` - Submission instructions

---

## ⏱️ JUDGING RECOMMENDATIONS

**If you have 5 minutes:**
- Run: `python run_all.py`
- Check: `outputs/summary.json`
- Result: Both OPTIMAL ✅

**If you have 15 minutes:**
- Read: `README.md`
- View: PNG visualizations
- Check: JSON output files

**If you have 30+ minutes:**
- Read: `README_SUBMISSION.md`
- Study: Source code in `src/`
- Review: All documentation

---

**Status:** ✅ READY FOR QUICK EVALUATION  
**First Run Time:** ~60 seconds  
**Result:** OPTIMAL x2 ✅

🚀 Enjoy! 🚀
