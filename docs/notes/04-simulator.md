# The simulator

A computer copy of a Syrian home. Code in `simulator/`, shared types and brains in `core/`, tests in `tests/`.

## The loop (every 15 minutes)
1. **Sun** (`solar.py`): panel power from real Damascus weather (or a synthetic clear-sky model, only for
   tests). `PVSystem`: rated power × irradiance/1000 × derate × temperature factor.
2. **Home** (`loads.py`): important devices on their hours (±10% day-to-day, own random numbers per device) and
   flexible **jobs** (earliest, preferred start, deadline; `interruptible: false` = cannot be paused).
3. **Grid** (`grid.py`): a random rationing pattern, or a real log (`start,end` rows, whole days).
4. **Brain** (`core/controllers/`): gets an `Observation`, returns a `Decision` (`grid_charge_w`,
   `use_grid_for_loads`, `run_jobs`, `reason`). Only `normal_home` exists now (Level 1).
5. **Engine** (`environment.py`, `_dispatch`): sun → important → flexible → battery → wasted; the rest from the
   grid or the battery; grid charging if asked. Meter counts the charger's loss. 12V model: the grid reaches the
   devices only through the charger (`loads_via_charger`) and `grid.max_w` limits all grid power.
6. **Bill** (`core/tariff.py`): price levels per 60-day cycle.

## Step-by-step engine
`Simulator.run()` uses `HomeSession`: `observe()` then `step(decision)` at every step. The same session is used
by live mode, so live and batch give identical numbers. A 1-year run takes about 1 second.

## Scenarios (`simulator/scenarios/*.yaml`, no code change needed)
- `damascus_home.yaml`: the example light-use home (see 02-facts-and-numbers.md).
- `model_12v.yaml`: the 12V prototype (20 W panel, 12 V 7 Ah SLA, laptop adapter as "grid", XL4015 0.5 A).
- Each has a `circuit:` part (labels, battery chemistry and voltage, panel voltages, sensor names) used only by
  the circuit view and the sensor model, never by the energy model.

## Live controls (`controls.py`, live mode only)
Device switches (auto/on/off + power), breakers (panels, battery, grid), sun %, grid auto/on/off, family use %,
set the battery level once. A flexible device switched ON runs now (or as extra load when no job waits); switched
OFF it never runs and the brain does not see its jobs. The batch run never uses controls; the default controls
change nothing (tested against saved baselines).

## Start settings (`config.py` `SETTINGS`)
`battery_start_pct, battery_min_pct, battery_wh, pv_w, charger_w, grid_on_hours, grid_off_hours, grid_skip_pct`,
applied to a copy of the YAML before the run (`apply_settings`). Seed: same seed = exactly the same days.

## Simulated sensors (`sensors.py`)
Turns each step's watts into what the ESP32 would read: panel V/A (MPPT holds Vmp; PWM pulls the panel to the
battery voltage), battery V/A (open-circuit voltage curve for LiFePO4 or lead-acid + I·R), battery temperature
(follows the air, warms with heavy current), grid V/A, load V/A, BH1750 lux (≈110 lux per W/m², max ~120 klux).
Simple on purpose; good for the pipeline and the dashboard, not for training the battery safety model.

## What the tests guarantee (`.venv/bin/python -m pytest`, 141 tests on 13 Dec 2026)
Energy is never created or lost; the battery stays in its limits; no grid during a cut; every seed has real cuts;
important before flexible; a washing machine is never paused; same seed = same result; a live run through the
backend equals the batch run exactly; every live control does what it says; sensors match the powers.

## Run it
```bash
.venv/bin/python -m simulator.run --start 2024-07-01 --days 30
.venv/bin/python -m simulator.run --scenario simulator/scenarios/model_12v.yaml --days 7
```
Results: `experiments/results/<scenario>__<brain>__<start>__<days>d__seed<seed>/` (summary.json, log.csv,
jobs.csv, charts). Not committed; regenerate them.
