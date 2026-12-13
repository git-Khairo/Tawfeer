# The live simulation (backend + dashboard)

## How it fits together
```
simulator/live.py (virtual ESP32)  ──HTTP JSON──►  backend (FastAPI, the brain runs here)  ──WebSocket──►  dashboard (React)
   observe → POST observation  ◄── command + sim control (speed, pause, step, controls)
   step    → POST readings (row + devices + jobs + sensors)
   end     → POST finished (summary)
```
The real ESP32 will use the same device API, so the backend and the dashboard will not change.

## Run it
```bash
.venv/bin/uvicorn backend.main:app --port 8000
npm --prefix frontend run dev        # then open http://localhost:5173  (http://localhost:5173/#circuit opens the circuit)
```

## Backend (`backend/`)
- `main.py` routes. Device: `POST /api/device/{id}/hello | observation | readings | finished`, `GET /api/device/{id}/sim`.
  Dashboard: `GET /api/options`, `GET /api/state`, `POST /api/sim/start` (scenario, brain, start, days, seed, speed,
  settings, keep_controls), `POST /api/sim/control` (speed, pause), `POST /api/sim/step` (one step while paused),
  `POST /api/sim/controls` (switches, breakers, what-if, battery level, brain overrides, reset), `POST /api/sim/stop`,
  `WS /ws`.
- `hub.py`: per device: profile, brain, running totals, bill per cycle, 3 days of history, decisions list (the
  person's own changes are logged as "You: …"), controls, brain overrides applied after the brain decides.
- `sim_runner.py`: starts `python -m simulator.live` as its own process.
- State in memory for now; PostgreSQL later (readings, decisions with reasons, bills).

## Dashboard (`frontend/`, Vite + React 19 + TypeScript, hand-made SVG, no chart library)
- **Run panel**: home, brain, first day, days, home settings for this run (battery, panels, charger, grid hours,
  seed), speed 1×…14,400×/Max, Start / Pause / Resume / **+1 step** / Stop.
- **House view**: sky by hour, sun/moon, clouds from irradiance, pylon, panels, inverter, battery, animated power
  flows, a tile per device. **Click a tile to switch the device off** (again = automatic).
- **Circuit view**: one-line diagram of every component with live V/A/W; click breakers and device relays;
  S1–S6 sensors with a legend. Works for the full-size home and the 12V model.
- **Device switches**: Auto/On/Off + power (W) for every device, its schedule, job progress and deadline.
- **Control panel**: sun strength, grid (rationing / force on / cut now), family use %, breakers, set battery %,
  override the brain (grid charging: brain/always/never + W; home on grid / sun + battery), reset all.
  Chips above the picture list every active change.
- **This step in detail**: all energy flows, sensor readings, the brain's command, totals so far, bill this
  cycle and the price level now.
- KPIs, last-24-hours chart, decisions list with reasons, final summary card (fair bill share vs meter bill).

## Demo ideas for the professors
1. July day, normal brain: battery full by ~09:00, sun wasted at noon while the grid charged it at night.
2. Cut the grid in the evening and watch the battery carry the home; drop the sun to 20% (a dusty day).
3. Switch the water heater ON at night: the bill and grid use jump; switch it to Auto again.
4. Pause and step 15 minutes at a time while reading the circuit's volts and amps.
5. Later: the same day with the planner and the AI brains, same seed, compare the bills.
