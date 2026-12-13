"""Tawfeer backend (FastAPI).

Devices (the simulator in live mode now, the ESP32 later) send what they see and get commands back; the
brain runs here. Dashboards watch everything live over a WebSocket.

    .venv/bin/uvicorn backend.main:app --reload

Device API (the same for the simulator and the ESP32):
    POST /api/device/{id}/hello         the device connects and says what home it is
    POST /api/device/{id}/observation   what it sees now -> the brain's command (+ speed/pause for a simulator)
    POST /api/device/{id}/readings      what it measured during the step
    POST /api/device/{id}/finished      a simulated run is over (its summary)
    GET  /api/device/{id}/sim           speed/pause/stop, polled by a paused simulator

Dashboard API:
    GET  /api/options                   homes (scenarios), brains, weather dates
    GET  /api/state                     everything the dashboard shows
    POST /api/sim/start | /api/sim/control | /api/sim/stop
    POST /api/sim/step                  one step while paused
    POST /api/sim/controls              device switches, breakers, sun, power cuts, battery level, brain overrides
    WS   /ws                            live frames
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Literal

import pandas as pd
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from core.controllers import CONTROLLERS
from core.wire import observation_from_dict
from backend.hub import REPO_ROOT, Hub, default_controls, list_scenarios, scenario_file
from simulator.config import SETTINGS, load_scenario
from backend.sim_runner import SimRunner

SIM_DEVICE = "sim-1"
WEATHER_CSV = REPO_ROOT / "data" / "weather" / "damascus_2022_2024.csv"

hub = Hub()
runner = SimRunner()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    runner.stop()


app = FastAPI(title="Tawfeer backend", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


@lru_cache(maxsize=1)
def weather_range() -> tuple[str, str]:
    times = pd.read_csv(WEATHER_CSV, usecols=["time"])["time"]
    return str(pd.Timestamp(times.iloc[0]).date()), str(pd.Timestamp(times.iloc[-1]).date())


# ====================================================================== device API
@app.post("/api/device/{device_id}/hello")
async def device_hello(device_id: str, info: dict):
    dev = hub.device(device_id)
    try:
        dev.hello(info)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    await hub.broadcast(dev.snapshot())
    return {"ok": True, "controller": dev.controller_name, "sim": dev.sim_control()}


@app.post("/api/device/{device_id}/observation")
async def device_observation(device_id: str, data: dict):
    dev = hub.device(device_id)
    try:
        obs = observation_from_dict(data)
    except (KeyError, TypeError, ValueError) as e:
        raise HTTPException(422, f"Bad observation: {e}") from None
    return hub.command_reply(dev, dev.decide(obs))


@app.post("/api/device/{device_id}/readings")
async def device_readings(device_id: str, reading: dict):
    dev = hub.device(device_id)
    try:
        frame = dev.reading(reading)
    except (KeyError, TypeError, ValueError) as e:
        raise HTTPException(422, f"Bad reading: {e}") from None
    await hub.broadcast({"type": "frame", "frame": frame, "totals": dev.totals_info(), "run": dev.run_info()})
    return {"ok": True, "sim": dev.sim_control()}


@app.post("/api/device/{device_id}/finished")
async def device_finished(device_id: str, summary: dict):
    dev = hub.device(device_id)
    dev.finished(summary)
    await hub.broadcast({"type": "run", "run": dev.run_info(), "totals": dev.totals_info()})
    return {"ok": True}


@app.get("/api/device/{device_id}/sim")
async def device_sim(device_id: str):
    return hub.device(device_id).sim_control()


# ====================================================================== dashboard API
@app.get("/api/options")
async def options():
    first, last = weather_range()
    return {"scenarios": list_scenarios(), "controllers": sorted(CONTROLLERS),
            "weather_from": first, "weather_to": last, "device_id": SIM_DEVICE, "settings": list(SETTINGS)}


@app.get("/api/state")
async def state():
    return hub.device(SIM_DEVICE).snapshot()


class StartRun(BaseModel):
    scenario: str = "damascus_home"
    controller: str = "normal_home"
    start: str | None = None
    days: int | None = Field(default=None, ge=1, le=1100)
    seed: int | None = None
    speed: float | None = Field(default=3600.0, ge=0)
    settings: dict[str, float | None] | None = None  # e.g. {"battery_start_pct": 30}; see simulator.config.SETTINGS
    keep_controls: bool = False  # keep the switches and overrides of the last run


class Control(BaseModel):
    speed: float | None = Field(default=None, ge=0)
    paused: bool | None = None


class DeviceSwitch(BaseModel):
    mode: Literal["auto", "on", "off"] | None = None
    power_w: float | None = Field(default=None, ge=0, le=20000)
    reset_power: bool = False


class ControlsPatch(BaseModel):
    """Only the fields that are sent change."""

    devices: dict[str, DeviceSwitch] | None = None
    grid: Literal["auto", "on", "off"] | None = None
    sun_pct: float | None = Field(default=None, ge=0, le=200)
    load_pct: float | None = Field(default=None, ge=0, le=300)
    pv_breaker: bool | None = None
    battery_breaker: bool | None = None
    grid_breaker: bool | None = None
    battery_pct: float | None = Field(default=None, ge=0, le=100)
    brain_grid_charge: Literal["auto", "force", "never"] | None = None
    brain_grid_charge_w: float | None = Field(default=None, ge=0)
    brain_home_supply: Literal["auto", "grid", "battery"] | None = None
    reset: bool = False


@app.post("/api/sim/start")
async def sim_start(run: StartRun, request: Request):
    if run.controller not in CONTROLLERS:
        raise HTTPException(400, f"Unknown brain '{run.controller}'.")
    try:
        scenario_file(run.scenario)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    settings = {k: v for k, v in (run.settings or {}).items() if v is not None}
    try:
        load_scenario(scenario_file(run.scenario), settings, start=run.start, days=run.days, seed=run.seed)
    except (ValueError, TypeError, KeyError) as e:
        raise HTTPException(400, f"Bad setting: {e}") from None
    if run.start:
        first, last = weather_range()
        begin = pd.Timestamp(run.start)
        end = begin + pd.Timedelta(days=run.days or 1)
        if begin < pd.Timestamp(first) or end > pd.Timestamp(last) + pd.Timedelta(days=1):
            raise HTTPException(400, f"Real weather covers {first} to {last}; pick days inside it.")

    dev = hub.device(SIM_DEVICE)
    dev.controller_name = run.controller
    dev.speed = run.speed or None
    dev.paused = False
    dev.stop = False
    dev.status = "starting"
    dev.settings = settings
    if not run.keep_controls:
        dev.controls = default_controls()
    host, port = request.scope.get("server") or ("127.0.0.1", 8000)
    runner.start(f"http://{host}:{port}", SIM_DEVICE, run.scenario, run.start, run.days, run.seed, dev.speed,
                 settings)
    await hub.broadcast({"type": "run", "run": dev.run_info()})
    return dev.run_info()


@app.post("/api/sim/control")
async def sim_control(ctl: Control):
    dev = hub.device(SIM_DEVICE)
    if ctl.speed is not None:
        dev.speed = ctl.speed or None
    if ctl.paused is not None:
        dev.paused = ctl.paused
        if dev.status in ("running", "paused"):
            dev.status = "paused" if ctl.paused else "running"
    await hub.broadcast({"type": "run", "run": dev.run_info()})
    return dev.run_info()


@app.post("/api/sim/step")
async def sim_step():
    """Move exactly one step (15 simulated minutes) while the run is paused."""
    dev = hub.device(SIM_DEVICE)
    if not dev.paused or dev.status not in ("running", "paused"):
        raise HTTPException(409, "Pause the run first, then step one step at a time.")
    dev.step_token += 1
    return dev.run_info()


@app.post("/api/sim/controls")
async def sim_controls(patch: ControlsPatch):
    dev = hub.device(SIM_DEVICE)
    try:
        said = dev.change_controls(patch.model_dump(exclude_none=True))
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    event = dev.decisions[-1] if said else None
    await hub.broadcast({"type": "controls", "controls": dev.controls, "event": event})
    return dev.controls


@app.post("/api/sim/stop")
async def sim_stop():
    dev = hub.device(SIM_DEVICE)
    dev.stop = True
    dev.paused = False
    runner.stop()
    if dev.status != "finished":
        dev.status = "stopped"
    await hub.broadcast({"type": "run", "run": dev.run_info()})
    return dev.run_info()


@app.websocket("/ws")
async def live(ws: WebSocket):
    await ws.accept()
    hub.watchers.add(ws)
    try:
        await ws.send_json(hub.device(SIM_DEVICE).snapshot())
        while True:
            await ws.receive_text()  # keeps the connection open; the dashboard sends nothing important
    except WebSocketDisconnect:
        pass
    finally:
        hub.watchers.discard(ws)
