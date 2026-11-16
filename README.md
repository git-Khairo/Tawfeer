# Tawfeer (توفير) — Smarter energy, smaller bills

AI that lowers the electricity bill of Syrian homes that have both solar panels and government electricity.
University graduation project, November 2026 – May 2027. The full plan is in [`docs/`](docs/)
(English and Arabic PDFs).

> **Status: Phase 1 (simulator) is built and tested.** Hardware, backend, AI models and dashboard come next.

## Folders

| Folder | What is inside | Phase |
|---|---|---|
| `core/` | Shared code: what the brain sees and decides, the bill, the brains (controllers) | 1 ✅ |
| `simulator/` | The computer copy of a Syrian home: sun, battery, devices, power cuts | 1 ✅ |
| `tests/` | Automatic checks (`pytest`) | 1 ✅ |
| `data/weather/` | Real hourly Damascus weather 2022–2024 | 1 ✅ |
| `scripts/` | Helper scripts (weather download) | 1 ✅ |
| `experiments/` | Comparison runs and thesis charts (results are regenerated, not committed) | 1 → 5 |
| `ai/` | The 5 AI models | 2+ |
| `backend/` | FastAPI server and database | 2+ |
| `firmware/` | ESP32 code | 2+ |
| `frontend/` | React dashboard | 2+ |
| `docs/` | Project plan PDFs, brand/logo files, Phase 1 charts | — |

## Setup (once)

Needs Python 3.11 or newer (3.12 recommended).

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Run the simulator

```bash
.venv/bin/python -m simulator.run
```

That simulates a typical Damascus home for January 2024 with the **normal home** brain (how homes work
today) and prints the bill, grid energy, wasted sun, comfort and battery numbers. More examples:

```bash
.venv/bin/python -m simulator.run --start 2024-07-01 --days 30          # a summer month
.venv/bin/python -m simulator.run --weather synthetic --sky cloudy       # made-up cloudy weather
.venv/bin/python -m simulator.run --seed 2                               # different power cuts
.venv/bin/python -m simulator.run --scenario simulator/scenarios/model_12v.yaml --days 7   # our 12V model
```

Each run saves `summary.json`, `log.csv` (every 15 minutes, with the brain's reason), `jobs.csv` and two charts
in `experiments/results/<scenario>__<brain>__<start>__<days>d__seed<seed>/`.

## Run the checks

```bash
.venv/bin/python -m pytest
```

They check, among other things, that energy is never created or lost by mistake, the battery stays within
its limits, no grid energy is used during a power cut, important devices are protected, and the same seed
always gives exactly the same result.

## How the simulator works (short)

A clock ticks every **15 minutes**. On each tick:

1. **Sun** (`simulator/solar.py`): panel power from real Damascus weather (`data/weather/`), or from a
   clear-sky model with random clouds.
2. **Home** (`simulator/loads.py`): important devices (always on when needed) and flexible jobs that can move
   in time (water heater, washing machine, pump).
3. **Grid** (`simulator/grid.py`): when government electricity is on: a random rationing pattern for now,
   the team's real grid log later.
4. **Brain** (`core/controllers/`): decides whether to charge the battery from the grid, whether to run the
   home from the grid or the battery, and which flexible jobs to run now.
5. **Engine** (`simulator/environment.py`): moves the energy (sun → home → battery → waste; grid → home →
   battery) and writes everything down. The **bill** (`core/tariff.py`) uses price levels per 2-month cycle.

Every setting of a home is in one YAML file in `simulator/scenarios/`. No code change is needed to try another
home, battery, panel size, grid pattern or price.

## For the AI team: adding a new brain

A brain is any class with a `name` and a `decide(obs) -> Decision` method. It gets an `Observation`
(time, sun now, important load now, grid on/off, battery level, pending flexible jobs, grid kWh used this
cycle) and returns a `Decision` (see `core/types.py`).

1. Copy `core/controllers/normal_home.py` to a new file and change `decide`.
2. Register it in `core/controllers/__init__.py` (`CONTROLLERS`).
3. Run it: `.venv/bin/python -m simulator.run --controller <name>`.

The same brain will later run on the real system through the backend, so it must only use what is in the
`Observation`, never the simulator's internals or future data. Forecasts come from the AI models, not from
peeking at the simulator.

## Assumptions to replace with real data

| Assumption | Where | Replace with |
|---|---|---|
| Price levels (600 / 1,400 SYP per kWh, 300 kWh first level) | `tariff:` in the scenario | Real levels from a bill |
| Home system: 4.4 kW panels, 10 kWh lithium battery, 2.4 kW grid charger | scenario | A typical Damascus system |
| Devices and their hours | scenario | Measured or surveyed home use |
| Grid: 2 h on / 4 h off with randomness | `grid.pattern` | Team's grid log (`grid.log`, CSV with `start,end`) |

## Data

Weather: [Open-Meteo](https://open-meteo.com/) historical archive, licence CC BY 4.0 (see `data/weather/README.md`).
