# Model 3: Battery safety

**Owner:** AI person 2 · **Model:** TimesFM (forecast) + XGBoost (classifier)
**Job:** predict battery voltage, current and temperature **30 minutes ahead**, then classify the battery as
**SAFE / WARNING / CRITICAL**, give the charge now and in 1 hour, and a recommended action.

## Why it matters
Model 3 can **always overrule** the planner: if the battery is WARNING or CRITICAL, safety comes before money.

## Inputs
| Input | Simulator now | Later (real hardware) |
|---|---|---|
| Battery voltage | `sensors.battery_v` (live frames) | INA219 on the battery (12V) / inverter |
| Battery current | `sensors.battery_a` (+ = charging) | same |
| Battery temperature | `sensors.battery_temp_c` | DS18B20 on the battery |
| Charge (SoC) by counting current | `soc` | computed on the ESP32 |
| Change per minute of each value | compute from the above | same |

The simulator's voltage and temperature come from a simple model (`simulator/sensors.py`): good enough to
build and test the pipeline, **not** to train the safety model. Train on the public datasets below.

## Output
```python
@dataclass
class BatteryState:
    level: str                  # "SAFE" | "WARNING" | "CRITICAL"
    soc_now: float
    soc_in_1h: float
    forecast_30min: dict        # voltage, current, temperature
    action: str                 # e.g. "stop grid charging", "cut flexible loads", "none"
    reason: str
```
The planner reads `level`. On WARNING it limits charge/discharge power; on CRITICAL it stops the action that
causes it, and the ESP32 rules (firmware) act on their own as the last line of defence.

## Training data
NASA PCoE, CALCE and Sandia battery datasets (lithium cells, 2.5–4.2 V).

## Decisions already taken (plan, changes table)
- The datasets are lithium. On our **12V lead-acid prototype** the model runs on real data but will only ever
  see SAFE. Hardware safety stays with the charge controller and the ESP32 rules. **We never create dangerous
  battery conditions to test it.**
- The AI study used "temperature rising more than 1 °C per second" as danger. That is the sign that thermal
  runaway has already started, too late to warn. Use a much lower rate for the early warning.

## Baselines it must beat
1. **Fixed thresholds** (voltage, temperature, rate of change), like a BMS.
2. "Next 30 minutes like the last 30 minutes" for the forecast part.

## How to test
- Forecast: MAE of voltage, current and temperature 30 minutes ahead.
- Classifier: precision and recall per class, and above all **how early** WARNING comes before a real fault
  in the datasets. A missed CRITICAL is much worse than a false WARNING: report the confusion matrix.
- In the simulator: switch the battery breaker off, set the battery to its floor, or force grid charging from
  the dashboard and check the planner obeys Model 3.

## Steps
1. Month 2: data pipeline for the datasets; threshold baseline.
2. Month 3: TimesFM forecast + XGBoost classifier; SHAP for the reasons.
3. Month 4: battery calibration with the hardware lead (12V); connect to the planner as an overrule.

## Done when
- It warns earlier than the threshold baseline with no more false alarms, on held-out battery cells.
