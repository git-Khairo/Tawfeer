# The planner (PuLP)

**Owner:** AI person 3 · **Tool:** PuLP (linear / mixed-integer optimization). Not machine learning: it turns
the predictions into the cheapest plan.

## Job
Every 15 minutes: build the **cheapest plan for the next 24 hours**, apply **only the first step**, and plan
again 15 minutes later with fresh data (receding horizon).

## The goal (from the AI study, with the real price levels)
```
min  Σ_t [ α · Cost_grid(t) + β · Wear_battery(t) + γ · Shed(t) ]
```
- **Cost_grid**: the Syrian bill rises in levels per 2-month cycle: the first 300 kWh cost 600 old SYP each,
  **only the kWh above 300** cost 1,400 each (confirmed by the team, Dec 2026). The planner must know how many
  kWh are already used this cycle: `Observation.cycle_grid_kwh`. Model it with two variables per step
  (energy at the low price up to what is left of the 300 kWh, the rest at the high price).
- **Wear_battery**: energy through the battery (charge + discharge), so it does not cycle for nothing.
- **Shed**: flexible energy not given or moved far from the family's usual time (comfort).

## Rules it must respect
- Energy in = energy out at every step (sun + grid + battery = home + charging + wasted).
- Battery between its limits (the plan says 20%–95%; the scenario files set `min_soc`/`max_soc`).
- Charge and discharge power limits, the grid charger limit, the charger's loss (`grid.charger_efficiency`).
- Grid power only when the grid is on (use Model 5's chance, or the forecast's expected hours).
- Important devices are never turned off. Flexible jobs run between their earliest time and deadline;
  a job that cannot be paused (washing machine) runs in one piece; up to 30% of the load may be shed.
- On the 12V model the grid reaches the devices only through the charger (`grid_loads_via_charger`).

## Inputs and output
- Input: the `Observation` (`core/types.py`) plus the 24 h forecasts of Models 1, 2 and 5, and Model 3's state.
- Output: a `Decision`: `grid_charge_w`, `use_grid_for_loads`, `run_jobs`, and a `reason` in plain words, e.g.
  "Water heater moved to 12:00: sun expected at noon. Saves about 2 kWh of grid energy."

## The experiment levels it creates (plan section 6)
| Brain name (in `CONTROLLERS`) | What it plans with |
|---|---|
| `normal_home` (exists) | no planner: level 1, the "before" bill |
| `planner_naive` | "tomorrow is like today" guesses: level 2 |
| `planner_ai` | Models 1, 2, 3, 5: level 3 |
| `planner_oracle` | the real future from the simulator: level 4, the best possible |

The oracle can read the future only in the simulator (`HomeSession.inputs`); it is the upper bound, never a
real brain.

## How to test
- Unit tests on tiny cases where the best plan is obvious (sunny tomorrow: do not charge from the grid tonight).
- Every level on the same test periods (sunny/cloudy weeks, few/many grid hours, summer/winter), same seed:
  `python -m simulator.run --controller planner_naive --start 2024-07-01 --days 30`.
- Measures (section 6): bill per cycle and saving %, grid kWh, important uptime (must stay 100%), flexible
  delay, wasted sun, lowest battery.
- Live demo: run it on the dashboard and use the control panel (cut the grid, clouds, switch a device on) to
  show it re-plans.
- Must solve in well under 15 minutes (aim: a few seconds) on the laptop.

## Steps
1. Month 2: planner with simple guesses (`planner_naive`) and the price levels; the oracle.
2. Month 3: plug in the AI forecasts (`planner_ai`); simple fixed rules as the fallback if it fails.
3. Month 4: produce the training cases for Model 4.
4. Month 5: the 5-level experiments.
