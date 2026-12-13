# Tawfeer (توفير) — Smarter energy, smaller bills

AI that lowers the electricity bill of Syrian homes that have both solar panels and government electricity.
University graduation project, November 2026 – May 2027. The full plan is in [`docs/`](docs/)
(English and Arabic PDFs).

> **Status: Phase 1 (simulator) is built and tested. The live simulation (backend + animated dashboard with full
> live control and a circuit view) works.** Hardware, the database and the AI models come next.
> Everything we know and decided is in [`docs/notes/`](docs/notes/README.md); the AI work plan is in [`ai/`](ai/README.md).

## Folders

| Folder | What is inside | Phase |
|---|---|---|
| `core/` | Shared code: what the brain sees and decides, the bill, the brains (controllers) | 1 ✅ |
| `simulator/` | The computer copy of a Syrian home: sun, battery, devices, power cuts | 1 ✅ |
| `tests/` | Automatic checks (`pytest`) | 1 ✅ |
| `data/weather/` | Real hourly Damascus weather 2022–2024 | 1 ✅ |
| `scripts/` | Helper scripts (weather download) | 1 ✅ |
| `experiments/` | Comparison runs and thesis charts (results are regenerated, not committed) | 1 → 5 |
| `ai/` | The 5 AI models + planner: one folder each, with a README on what to build | 2+ |
| `backend/` | FastAPI server: device API, the brain, live feed (database later) | 2 🟡 |
| `firmware/` | ESP32 code | 2+ |
| `frontend/` | React dashboard: the animated live home | 2 🟡 |
| `docs/` | Project plan PDFs, report, brand/logo files, Phase 1 charts, **project notes** (`docs/notes/`) | — |

## Setup (once)

Needs Python 3.11 or newer (3.12 recommended), and Node.js 20+ for the dashboard.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm --prefix frontend install
```

## Watch the live simulation

Two terminals:

```bash
.venv/bin/uvicorn backend.main:app --port 8000
```

```bash
npm --prefix frontend run dev
```

Open http://localhost:5173, pick a home, a brain, a day and a speed, and press **Start**. The backend starts the
simulated home (`simulator/live.py`) as its own process. It behaves like the real ESP32: every 15 simulated
minutes it sends what it sees to the backend, the brain (running on the backend) answers with a command, and
the home reports what it measured. The dashboard shows the house (sun, panels, battery, grid, every device and the
power flowing between them), the brain's reason for each decision, the bill, and the last 24 hours. At the end
it shows the run's summary, which is exactly the same as a batch run of the same days (a test checks this).

You control everything while it runs: a switch (Auto / On / Off + power) on every device, the breakers of the
panels, battery and grid, the sun strength, a power cut or the grid forced on, how much the family uses, the
battery level, and the brain's choices (grid charging, home supply). Pause and press **+1 step** to move 15
minutes at a time. The **Circuit** tab shows every component (panels, MPPT/PWM, battery, charger, inverter,
transfer switch, meter, breakers, a relay per device, the ESP32) with live volts, amps and watts, and the six
sensors the ESP32 reads.

## Run the simulator

```bash
.venv/bin/python -m simulator.run
```

That simulates an example (light-use) Damascus home for January 2024 with the **normal home** brain (how homes work
today) and prints the bill, grid energy, wasted sun, comfort and battery numbers. More examples:

```bash
.venv/bin/python -m simulator.run --start 2024-07-01 --days 30          # a summer month
.venv/bin/python -m simulator.run --weather synthetic --sky cloudy       # made-up cloudy weather
.venv/bin/python -m simulator.run --seed 2                               # different power cuts
.venv/bin/python -m simulator.run --scenario simulator/scenarios/model_12v.yaml --days 7   # our 12V model
```

Each run saves `summary.json`, `log.csv` (every 15 minutes, with the brain's reason), `jobs.csv` and two charts
in `experiments/results/<scenario>__<brain>__<start>__<days>d__seed<seed>/`.

## Run the checks (all of them, including the backend)

```bash
.venv/bin/python -m pytest
```

They check, among other things, that energy is never created or lost by mistake, the battery stays within
its limits, no grid energy is used during a power cut, every seed gives real power cuts, important devices
are served before flexible ones, a washing machine is never paused, and the same seed always gives exactly
the same result.

## How the simulator works (short)

A clock ticks every **15 minutes**. On each tick:

1. **Sun** (`simulator/solar.py`): panel power from real Damascus weather (`data/weather/`), or from a
   clear-sky model with random clouds.
2. **Home** (`simulator/loads.py`): important devices (served first whenever they are needed) and flexible
   jobs that can move in time (water heater, washing machine, pump). A job marked `interruptible: false`
   (the washing machine) runs to the end once it starts.
3. **Grid** (`simulator/grid.py`): when government electricity is on: a random rationing pattern for now
   (about 7 h a day, like Damascus in late 2025), the team's real grid log later. A grid log must record
   whole days that cover the simulated dates, so it needs weather for the same dates.
   `grid.charger_efficiency` adds the charger's loss to the metered grid energy. `grid.max_w` limits the total
   grid power, and `grid.loads_via_charger` says the devices get grid power only through the charger (both used
   by the 12V model, where the lamp, fan and charging share one 7 W path).
4. **Brain** (`core/controllers/`): decides whether to charge the battery from the grid, whether to run the
   home from the grid or the battery, and which flexible jobs to run now.
5. **Engine** (`simulator/environment.py`): moves the energy (sun → home → battery → waste; grid → home →
   battery) and writes everything down. The **bill** (`core/tariff.py`) uses price levels per 2-month cycle.

Every setting of a home is in one YAML file in `simulator/scenarios/`. No code change is needed to try another
home, battery, panel size, grid pattern or price.

Use the real weather file for results. `--weather synthetic` is sunlight on flat ground (not on tilted panels),
so it is only for tests and quick checks; pick sunny and cloudy weeks from the real file instead.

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
| Price levels: the official household levels since Nov 2025, in **old** SYP (600 per kWh up to 300 kWh per cycle, 1,400 above; 6 / 14 new SYP) | `tariff:` in the scenario | Confirm on a real bill whether only the kWh above 300 cost 1,400 (as modelled) or the whole bill |
| Home system: 4.4 kW panels, 10 kWh lithium battery, 2.4 kW grid charger | scenario | A typical Damascus system |
| Devices and their hours: a **light-use** home (about 15-16 kWh a day, no air conditioner and no electric room heater, same all year), whose bill is about 0.55-0.75 million old SYP per cycle (higher in winter) | scenario | A real bill's kWh per cycle (the owner reports 2-3 million old SYP for a typical home) and a survey of home devices |
| Grid: 2 h on / 4 h off with randomness (late 2025; 2026 reports show more hours) | `grid.pattern` | Team's grid log (`grid.log`, CSV with `start,end`) |

## Data

Weather: [Open-Meteo](https://open-meteo.com/) historical archive, licence CC BY 4.0 (see `data/weather/README.md`).
