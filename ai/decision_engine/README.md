# Model 4: Decision engine

**Owner:** AI person 3 · **Model:** XGBoost multi-output
**Job:** a **fast learned copy of the planner**. It runs in milliseconds, so a copy can run on the ESP32
itself when the laptop or Wi-Fi is down: a smart fallback instead of fixed rules.

## Inputs
- The outputs of Models 1, 2, 3 and 5 (the forecasts and the battery state).
- Time features (hour, weekday).
- The `Observation`: battery charge, grid on now, kWh already used this cycle (where it is in the price
  levels), jobs waiting and their deadlines.
- **Inputs that look ahead** (plan, changes table): sun expected tomorrow, grid hours expected tonight,
  position in the price levels. Saving money depends on the future, so the model has to see it.

## Output
The first step of the plan: main energy source (`use_grid_for_loads`), grid charging power (`grid_charge_w`),
which flexible devices are on or off (`run_jobs`), as a `Decision` with a reason.
Register it as the brain `decision_engine` in `core/controllers/__init__.py`.

## Training data
**Cases solved by the planner.** Each training case is a **full 24-hour situation** and the label is the
**first step of the best 24-hour plan** (not 10,000 random single moments, as the AI study first said).
Generate them by running the planner over many simulator periods, seeds and homes; the start settings
(`simulator/config.py` `SETTINGS`: battery size, panels, grid hours, ...) give variety.

## How it is judged
Mainly by the **bill it produces in the simulator** (level 3b in plan section 6), not by "more than 85% the
same decisions as the planner": a few wrong decisions can cost a lot, and the bill is what the customer pays.
Also report: agreement with the planner, important uptime (must stay 100%), decision time.

## Baselines
- `normal_home` (fixed rules) and the planner itself (the target).

## The ESP32 copy
- Export the trees to C (for example with `m2cgen` or by hand from the XGBoost dump) for the firmware.
- Commands from the backend expire after 1 minute if not renewed; then the ESP32 runs this copy, or its
  fixed safety rules if the copy is missing.

## Steps
1. Month 4: generate planner cases; first XGBoost.
2. Month 5: tune on the bill; SHAP reasons; the C export for the firmware.

## Done when
- Its bill is close to the planner's on the test periods, important devices stay at 100%, and one decision
  takes milliseconds.
