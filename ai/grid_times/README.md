# Model 5: Grid times

**Owner:** AI person 2 · **Model:** XGBoost classifier
**Job:** predict when government electricity comes and goes: the **chance of grid for each of the next
24 hours**, and the minutes until it returns.

## Why the planner needs it
If the grid will come at 02:00, the battery may run lower in the evening. If tonight has few grid hours, charge
now. The AI study predicted only "the next hour, yes or no". The plan changed that: the planner needs to see
the whole night.

## Inputs
| Input | Where it comes from |
|---|---|
| Hour of day, weekday | timestamp |
| Last 7 days of grid on/off history | `grid_available` (simulator log), later the grid voltage sensor |
| Minutes since the last cut and since the last return | computed from the history |

## Output
```python
def forecast(history: pd.Series, now: pd.Timestamp, hours: int = 24) -> pd.DataFrame:
    """columns: p_grid (0..1) for each hour; plus minutes_to_return (expected) if the grid is off now."""
```

## Training data
- **Our own grid log**: start recording now with the real Damascus home (`data/grid/`, columns `start,end`;
  the simulator reads it with `grid.log`, see `simulator/grid.py`). This is the data that counts.
- Generated data with the known Syrian pattern (the simulator's `RationingPattern`, any seed) **for
  pre-training only**. Results are reported on real logged data only, otherwise the model just learns our
  invented pattern (plan, changes table).
- Reality changes: 2 h on / 4 h off in late 2025, 12–20 h a day at times in 2026, more cuts after the
  30 Sep 2026 pipeline blast. Weekly retraining has to follow these changes.

## Baselines it must beat
1. **Same as yesterday** at the same hour.
2. The **average** chance of grid for each hour over the last 7 days.

## How to test
- Brier score and log loss of `p_grid`, accuracy of "minutes until it returns", per hour ahead (1 h, 6 h, 24 h).
- Calibration: when the model says 70%, the grid should come about 70% of the time.
- Final test: the planner's bill with this forecast vs the baselines.

## Steps
1. Month 1: start the real grid log (whole days, from 00:00 to 24:00).
2. Month 2: features and baselines on generated data; pre-train.
3. Month 3: fine-tune on the real log as it grows; connect to the planner.

## Done when
- On the real log it beats "same as yesterday" and is well calibrated.
