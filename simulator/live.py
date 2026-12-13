"""Live mode: the simulated home acts like the real ESP32 and talks to the backend over HTTP.

The brain does NOT run here. Every step (15 simulated minutes) the virtual device:

1. sends what it sees to the backend      POST /api/device/{id}/observation  -> the backend's command
2. switches the devices as commanded      (the simulator moves the energy for this step)
3. reports what it measured               POST /api/device/{id}/readings

The real ESP32 will use the same three steps, so the backend and the dashboard do not care whether a real
or a simulated home is connected. The speed, pause/stop/step-once and the live controls (device switches,
breakers, sun, power cuts, battery level; see simulator/controls.py) come back with every reply, so the
dashboard controls the run. Each reading also carries what the sensors would measure (simulator/sensors.py).
At the end the device sends its summary. With the default controls it is exactly the same as a batch run of
the same scenario and brain.

Run it on its own (the backend must be running):

    .venv/bin/python -m simulator.live --start 2024-07-01 --days 2 --speed 3600

Usually the backend starts it for you when you press Start on the dashboard.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Callable

import httpx

from core.wire import decision_from_dict, observation_to_dict, plain
from simulator.config import Scenario, load_scenario
from simulator.controls import Controls
from simulator.environment import REPO_ROOT, Simulator
from simulator.sensors import circuit_settings, read_sensors

DEFAULT_SCENARIO = REPO_ROOT / "simulator" / "scenarios" / "damascus_home.yaml"


def home_profile(sc: Scenario) -> dict:
    """The home's fixed facts, sent once when the device connects (the dashboard picture and the bill)."""
    t = sc.tariff
    return {
        "scenario": sc.name,
        "description": sc.description,
        "pv_rated_w": sc.pv.rated_w,
        "battery_capacity_wh": sc.battery.capacity_wh,
        "battery_min_soc": sc.battery.min_soc,
        "battery_max_soc": sc.battery.max_soc,
        "battery_initial_soc": sc.battery.initial_soc,
        "battery_max_charge_w": sc.battery.max_charge_w,
        "battery_max_discharge_w": sc.battery.max_discharge_w,
        "grid_charger_max_w": sc.grid_charger_max_w,
        "grid_max_w": sc.grid_max_w,
        "grid_loads_via_charger": sc.grid_loads_via_charger,
        "grid_pattern": None if sc.grid_pattern is None else {
            "on_hours": sc.grid_pattern.on_hours, "off_hours": sc.grid_pattern.off_hours,
            "skip_probability": sc.grid_pattern.skip_probability},
        "step_minutes": sc.step_minutes,
        "important_devices": [
            {"name": d.name, "power_w": d.power_w, "windows": [list(w) for w in d.windows]}
            for d in sc.important_devices
        ],
        "flexible_devices": [
            {"name": d.name, "power_w": d.power_w, "hours_per_run": d.hours_per_run, "preferred_hour": d.preferred_hour,
             "earliest_hour": d.earliest_hour, "deadline_hour": d.deadline_hour, "every_days": d.every_days,
             "interruptible": d.interruptible}
            for d in sc.flexible_devices
        ],
        "circuit": {**sc.circuit, **circuit_settings(sc.circuit)},
        "tariff": {
            "tiers": [{"up_to_kwh": tier.up_to_kwh, "price_per_kwh": tier.price_per_kwh} for tier in t.tiers],
            "cycle_days": t.cycle_days,
            "currency": t.currency,
            "placeholder": t.placeholder,
        },
    }


class RemoteBrain:
    """Stands in for the brain inside the simulator: the real decisions come from the backend."""

    def __init__(self) -> None:
        self.name = "remote"

    def decide(self, obs):  # pragma: no cover - never called in live mode
        raise RuntimeError("In live mode the backend decides.")


def run_live(
    client: httpx.Client,
    scenario: Scenario,
    device_id: str = "sim-1",
    speed: float | None = 3600.0,
    scenario_file: str | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> dict | None:
    """Run the scenario as a live device. speed = simulated seconds per real second (None = as fast as possible).

    Returns the summary at the end, or None if the dashboard stopped the run.
    """
    brain = RemoteBrain()
    session = Simulator(scenario, brain).session()
    base = f"/api/device/{device_id}"
    steps = len(session.inputs)
    step_seconds = scenario.step_minutes * 60

    hello = client.post(f"{base}/hello", json={
        "kind": "simulator",
        "scenario": scenario.name,
        "scenario_file": scenario_file,
        "start": scenario.start.isoformat(),
        "days": scenario.days,
        "seed": scenario.seed,
        "step_minutes": scenario.step_minutes,
        "steps": steps,
        "profile": home_profile(scenario),
    })
    hello.raise_for_status()
    sim = hello.json().get("sim", {})
    if "speed" not in sim:
        sim["speed"] = speed
    token = sim.get("step_token", 0)  # pressing "one step" while paused raises the token by one
    applied: dict | None = None
    battery_temp: float | None = None

    def poll() -> dict:
        return client.get(f"{base}/sim").json()

    while not session.done:
        tick = clock()
        stepping = False
        while sim.get("paused") and not sim.get("stop"):
            if sim.get("step_token", token) != token:
                token, stepping = sim["step_token"], True
                break
            sleep(0.25)
            sim = poll()
        if sim.get("stop"):
            return None

        wanted = sim.get("controls") or {}
        if wanted != applied:  # the person changed a switch, a breaker, the sun, ...
            try:
                session.controls = Controls.from_dict(wanted)
            except (TypeError, ValueError):
                pass  # the backend checks controls first; keep the last good ones
            applied = wanted

        obs = session.observe()
        r = client.post(f"{base}/observation", json=observation_to_dict(obs))
        r.raise_for_status()
        reply = r.json()
        sim = reply.get("sim", sim)
        brain.name = reply.get("controller", brain.name)
        decision = decision_from_dict(reply["command"])

        t = session.time
        row = session.step(decision)
        sensors = read_sensors(row, scenario.circuit, scenario.battery.capacity_wh, battery_temp, scenario.step_hours)
        battery_temp = sensors["battery_temp_c"]
        reading = {
            **plain(row),
            "step": session.i,
            "steps": steps,
            "devices": session.devices_now(t),
            "flexible": {**session.sim.last_flexible_w, **session.manual_w},
            "jobs": [
                {"device": j.device, "remaining_wh": j.remaining_wh, "energy_wh": j.energy_wh,
                 "deadline": j.deadline, "preferred_start": j.preferred_start, "started": j.first_run is not None}
                for j in session.active if j.remaining_wh > 1e-6
            ],
            "sensors": sensors,
            "decision": reply["command"],
        }
        r = client.post(f"{base}/readings", json=plain(reading))
        r.raise_for_status()
        sim = r.json().get("sim", sim)  # pause/stop/controls take effect before the next step

        # wait for the next step in short pieces, so pause, stop and speed changes are seen quickly
        slept = 0.0
        while not stepping and sim.get("speed") and not sim.get("paused") and not sim.get("stop"):
            left = step_seconds / sim["speed"] - max(clock() - tick, slept)
            if left <= 0:
                break
            piece = min(0.5, left)
            sleep(piece)
            slept += piece
            if left > piece:
                sim = poll()

    summary = plain(session.result().summary)
    client.post(f"{base}/finished", json=summary).raise_for_status()
    return summary


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--api", default="http://127.0.0.1:8000", help="backend address")
    p.add_argument("--device", default="sim-1")
    p.add_argument("--scenario", type=Path, default=DEFAULT_SCENARIO)
    p.add_argument("--start", help="first day, e.g. 2024-07-01")
    p.add_argument("--days", type=int)
    p.add_argument("--seed", type=int)
    p.add_argument("--settings", help='start settings as JSON, e.g. {"battery_start_pct": 30} (see config.SETTINGS)')
    p.add_argument("--speed", type=float, default=3600.0,
                   help="simulated seconds per real second (3600 = one hour per second); 0 = as fast as possible")
    args = p.parse_args(argv)

    settings = json.loads(args.settings) if args.settings else None
    scenario = load_scenario(args.scenario, settings, start=args.start, days=args.days, seed=args.seed)
    with httpx.Client(base_url=args.api, timeout=10.0) as client:
        try:
            summary = run_live(client, scenario, args.device, args.speed or None, scenario_file=str(args.scenario))
        except httpx.HTTPError as e:
            print(f"Could not talk to the backend at {args.api}: {e}", file=sys.stderr)
            return 1
    print("stopped by the dashboard" if summary is None else
          f"done: {summary['grid_kwh']:.1f} kWh from the grid, bill {summary['bill_for_period_syp']:,.0f} {summary['currency']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
