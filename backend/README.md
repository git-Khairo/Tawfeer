# Backend

FastAPI server. Receives what a device sees, runs the brain, sends commands back, and streams everything to the
dashboard. The device is the simulator in live mode for now (`simulator/live.py`) and the ESP32 later; both use
the same API, so nothing here changes when the real hardware arrives.

```bash
.venv/bin/uvicorn backend.main:app --port 8000      # API docs: http://127.0.0.1:8000/docs
```

| File | What it does |
|---|---|
| `main.py` | The routes: device API, dashboard API, WebSocket `/ws` |
| `hub.py` | What the backend knows about each home: settings, the brain, running totals, the bill, history, the person's live controls and brain overrides |
| `sim_runner.py` | Starts the simulated home as its own process when the dashboard presses Start |

The message format is in `core/wire.py`. State is kept in memory for now; PostgreSQL comes next and will store the
same things (readings, decisions with reasons, bills).

Live controls (dashboard → backend → device): `POST /api/sim/controls` changes device switches, breakers, sun %,
power cuts, family use %, the battery level and the brain overrides (only the fields sent change; `reset` puts
everything back). `POST /api/sim/step` moves one step while paused. The device gets the controls with every
reply (`sim.controls`); see `simulator/controls.py`. Brain overrides are applied here, after the brain decides,
and noted in the decision's reason.
