# AI: the models and the planner

Tawfeer's AI is **5 models plus a planner** (section 5 of the project plan in `docs/`). Each has its own
folder here, with a README that says what to build, with which data, how to test it and when it is done.

| Folder | What it is | Kind | Owner (plan section 9) |
|---|---|---|---|
| [`solar_forecast/`](solar_forecast/README.md) | Model 1: solar power for the next 24 h | Moirai-1.1-R-Large (foundation model) | AI person 1 |
| [`consumption_forecast/`](consumption_forecast/README.md) | Model 2: home use for the next 24 h, strange use | MOMENT (foundation model) | AI person 1 |
| [`battery_safety/`](battery_safety/README.md) | Model 3: battery state SAFE / WARNING / CRITICAL | TimesFM + XGBoost | AI person 2 |
| [`decision_engine/`](decision_engine/README.md) | Model 4: a fast learned copy of the planner | XGBoost multi-output | AI person 3 |
| [`grid_times/`](grid_times/README.md) | Model 5: when government electricity comes and goes | XGBoost classifier | AI person 2 |
| [`planner/`](planner/README.md) | The cheapest 24-hour plan from the predictions | PuLP (optimization, not learning) | AI person 3 |

## How they work together

```
every 15 minutes
  Model 1 sun forecast ─┐
  Model 2 use forecast ─┼─► planner (PuLP): cheapest plan for the next 24 h ─► first step = the command
  Model 5 grid forecast ┘                         ▲
  Model 3 battery state ── can always overrule ───┘   (WARNING / CRITICAL: safety before money)
  Model 4 learns the planner's choices; runs in milliseconds, even on the ESP32 when Wi-Fi is down
```

## Rules for every model (the same for all six folders)

1. **One interface.** A brain is anything with `decide(Observation) -> Decision`
   (see `core/types.py` and `core/controllers/base.py`). The planner and Model 4 become brains. Models 1, 2, 3
   and 5 are *predictors* that the planner calls. Register every brain in `core/controllers/__init__.py`
   (`CONTROLLERS`); then it appears in the dashboard's **Brain** list and in `python -m simulator.run --controller`.
2. **Beat a simple baseline**, in numbers. Every README names its baseline ("tomorrow is like today", plain
   XGBoost, ...). If the model does not beat it, the planner uses the baseline.
3. **No peeking at the future.** A model may only use data from before "now". The simulator gives the brain
   only the `Observation` of the current step. Forecast tests must split by time (train on earlier weeks,
   test on later weeks), never at random.
4. **Same data for everyone.** Use the simulator's runs (`experiments/results/.../log.csv`) and the real data
   from the 12V prototype later. The column names below are the ones the simulator writes today.
5. **Versions.** Save every trained model with a version number. Every prediction records which version made
   it. A new weekly version replaces the old one only if it predicts better on the last days.
6. **Explain.** Every decision keeps a short reason in plain words (the `reason` field). XGBoost models also
   get SHAP values.
7. **Numbers come from experiments, never written by hand** (plan section 6).

## Data the simulator gives you today

- **Log of a run** (`python -m simulator.run`, then `experiments/results/<run>/log.csv`), one row per
  15 minutes: `irradiance_wm2, temp_c, solar_w, important_w, grid_available, flexible_w, solar_to_home_w,
  solar_to_battery_w, solar_wasted_w, battery_to_home_w, grid_to_home_w, grid_to_battery_w, grid_w, soc,
  unserved_important_w, unserved_flexible_w, reason`.
- **Live frames** (the dashboard's `/api/state`, or later the database): the same, plus what the sensors would
  read (`sensors`: `pv_v, pv_a, battery_v, battery_a, battery_temp_c, grid_v, grid_a, load_v, load_a, lux,
  air_temp_c`), the power of each device (`devices`, `flexible`) and the jobs still waiting (`jobs`).
- **Real weather** for Damascus 2022-2024: `data/weather/damascus_2022_2024.csv` (Open-Meteo).
- **What-if tests**: in a live run you can cut the grid, change the sun, switch devices and set the battery
  level (dashboard control panel). Use this to show the professors how each brain reacts.

## Suggested folder layout inside each model folder

```
ai/<model>/
  README.md        this plan
  data.py          load and prepare the training data (time split)
  model.py         the model: fit(), predict(), save(), load()
  baseline.py      the simple baseline it must beat
  evaluate.py      the metrics in the README, model vs baseline, results to experiments/results/
  notebooks/       experiments (not imported by other code)
```
