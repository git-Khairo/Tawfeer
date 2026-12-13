# Model 1: Solar forecast

**Owner:** AI person 1 · **Model:** Moirai-1.1-R-Large (Salesforce, foundation model for time series)
**Job:** predict the solar power of the home for the **next 24 hours**, every 15 minutes, with a range.

## Why the planner needs it
"Charge less from the grid tonight because tomorrow is sunny" is the main saving. That needs a forecast of
tomorrow's sun. Without it the battery is filled from the grid at night and the sun is wasted the next noon
(in the July runs about 30 kWh of sun is wasted in 2 days).

## Inputs
| Input | Where it comes from now | Later (real home) |
|---|---|---|
| Last 72 h of solar power | `solar_w` in the simulator log | INA219 on the panel (12V) / inverter |
| Light | `irradiance_wm2` (and `sensors.lux`) | BH1750 (MTreg 31, diffuser) |
| Temperature, humidity | `temp_c` | BME280 |
| Cloud cover forecast | Open-Meteo forecast API | same |
| Sunrise and sunset | compute from latitude/longitude (`simulator/solar.py` has `solar_elevation_deg`) | same |

## Output
```python
def forecast(history: pd.DataFrame, now: pd.Timestamp, hours: int = 24) -> pd.DataFrame:
    """index: the next 24 h in 15-minute steps (or hourly); columns: p10_w, p50_w, p90_w (watts)."""
```
p50 is the best guess; p10–p90 is the low–high range the planner can use to stay safe on cloudy days.

## Training data
- Kaggle solar plant data (India) and NASA POWER for pre-training / fine-tuning.
- Open-Meteo history for Damascus (we already have 2022-2024 in `data/weather/`), turned into panel power
  with `PVSystem.power_w` from `simulator/solar.py`.
- Later: our own 12V panel's INA219 readings.

## Baselines it must beat
1. **Tomorrow is like today** (the same 15-minute values as 24 h ago).
2. **Clear sky × yesterday's clearness** (a simple physics guess).
3. Plain **XGBoost** on the same inputs.

## How to test
- Time split: train on 2022–2023, test on 2024 (never random rows).
- Metrics: MAE and RMSE in W (and as % of the panel's rated power), daily energy error in kWh,
  coverage of the p10–p90 range (should hold about 80% of the real values).
- Report summer and winter, sunny and cloudy weeks apart (plan section 6).
- Final test: the planner's bill with this forecast vs with the baselines (level 3 vs level 2 in section 6).

## Steps
1. Month 1: run Moirai zero-shot on Damascus weather; measure against the baselines. Check it runs on the
   laptop in time (every 15 minutes); keep XGBoost ready as a fallback (plan risk table).
2. Month 2: fine-tune on the public data and Damascus history; add the cloud forecast as an input.
3. Month 3: weekly retraining with version numbers; connect to the planner.
4. Month 4+: compare on the 12V prototype's real data.

## Done when
- It beats "tomorrow is like today" on the 2024 test year, in MAE and in the planner's bill.
- `forecast()` answers in a few seconds on the laptop and records its model version.
