# Model 2: Consumption forecast

**Owner:** AI person 1 · **Model:** MOMENT (CMU foundation model). Check the exact name: in the MOMENT family
the 385M-parameter model is **MOMENT-1-large**, not "Base" (plan, changes table).
**Job:** predict the home's power use for the **next 24 hours**, and flag strange consumption.

## Why the planner needs it
To know how much battery the evening and the night will need, and so how much to charge from the grid.

## Inputs
| Input | Where it comes from now | Later (real home) |
|---|---|---|
| Last 7 days of consumption | `important_w + flexible_w` in the simulator log | INA219 on the loads (12V) / inverter |
| Hour of day, weekday | from the timestamp | same |
| Weekend (Friday/Saturday in Syria), holidays | a holiday calendar | same |
| Temperature | `temp_c` | BME280 |
| **Grid available now** | `grid_available` | grid voltage sensor |

"Grid available now" was added to the AI study on purpose: Syrian families run heavy devices when the grid
comes, so use depends on the grid.

## Output
```python
def forecast(history: pd.DataFrame, now: pd.Timestamp, hours: int = 24) -> pd.DataFrame:
    """columns: p10_w, p50_w, p90_w for the important load; the flexible jobs are known to the planner."""

def is_strange(history: pd.DataFrame, now: pd.Timestamp) -> tuple[bool, str]:
    """True + a short reason when use is far from the forecast (e.g. 'fridge left open? +300 W for 2 h')."""
```
Predict the **important** load. Flexible devices are planned by the planner, so they are not forecast.

## Training data
- UCI household power (France) and London smart meter data for pre-training.
- The simulator's homes (careful: they are generated, so they only check the code; report results on real data).
- Later: the 12V prototype and a real Damascus home's meter (needed anyway to calibrate the home; see the
  note about the light-use home in `simulator/scenarios/damascus_home.yaml`).

## Baselines it must beat
1. **Same time last week** (and same time yesterday).
2. Average profile by hour and weekday.
3. Plain **XGBoost**.

## How to test
- Time split; MAE/RMSE in W, daily energy error, evening peak error (17:00–23:00 matters most).
- Strange-use detection: inject faults in a copy of the data (a device left on, a missing device) and measure
  how many are found and how many false alarms. You can also make faults live: switch a device ON on the
  dashboard and see if the model flags it.
- Compare MOMENT with **Chronos-2** (2025): MOMENT takes each series alone and needs a short fine-tune;
  Chronos-2 accepts extra inputs. Examiners may ask why one was chosen.

## Steps
1. Month 1: zero-shot MOMENT vs baselines on the public data.
2. Month 2: fine-tune; add the grid-available input; test Chronos-2 next to it.
3. Month 3: strange-use flag with plain-words reasons; weekly retraining.

## Done when
- It beats "same time last week" on held-out weeks, and the strange-use flag finds injected faults with few
  false alarms.
