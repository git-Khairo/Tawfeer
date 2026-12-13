"""What the backend knows about each connected home: its settings, the brain, live numbers and history.

Kept in memory for now. PostgreSQL comes later and will store the same things (readings, decisions, bills).
"""

from __future__ import annotations

import copy
from collections import deque
from dataclasses import dataclass, field, replace
from pathlib import Path

import pandas as pd
import yaml
from fastapi import WebSocket

from core.controllers import CONTROLLERS, make_controller
from core.tariff import Tariff
from core.types import Decision, Observation
from core.wire import decision_to_dict, plain
from simulator.config import SETTINGS, load_scenario
from simulator.controls import Controls
from simulator.live import home_profile as profile_of

REPO_ROOT = Path(__file__).resolve().parent.parent
SCENARIO_DIR = REPO_ROOT / "simulator" / "scenarios"
HISTORY_STEPS = 96 * 3  # three days of 15-minute frames for the charts
DECISIONS_KEPT = 60


def scenario_file(name: str) -> Path:
    path = (SCENARIO_DIR / f"{name}.yaml").resolve()
    if path.parent != SCENARIO_DIR.resolve() or not path.exists():
        raise ValueError(f"Unknown scenario '{name}'.")
    return path


def scenario_settings(data: dict) -> dict:
    """The current value of every start setting (config.SETTINGS) in a scenario's YAML content."""
    out = {}
    for name, (path, scale) in SETTINGS.items():
        node = data
        for key in path:
            node = node.get(key) if isinstance(node, dict) else None
        out[name] = None if node is None else round(float(node) / scale, 6)
    return out


def list_scenarios() -> list[dict]:
    out = []
    for path in sorted(SCENARIO_DIR.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        out.append({
            "name": data["name"],
            "description": data.get("description", ""),
            "start": str(data["period"]["start"]),
            "days": int(data["period"].get("days", 30)),
            "settings": scenario_settings(data),
        })
    return out


def home_profile(name: str) -> dict:
    """The home's fixed facts for the dashboard picture and the bill (same as the simulator sends)."""
    return profile_of(load_scenario(scenario_file(name)))


def default_controls() -> dict:
    """Live controls with nothing changed (see simulator/controls.py), plus the brain overrides."""
    return {
        "devices": {},
        "grid": "auto",
        "sun_pct": 100.0,
        "load_pct": 100.0,
        "pv_breaker": True,
        "battery_breaker": True,
        "grid_breaker": True,
        "set_soc": None,
        "set_soc_id": 0,
        "brain": {"grid_charge": "auto", "grid_charge_w": None, "home_supply": "auto"},
    }


@dataclass
class Totals:
    steps: int = 0
    hours: float = 0.0
    grid_kwh: float = 0.0
    grid_to_battery_kwh: float = 0.0
    solar_kwh: float = 0.0
    solar_used_kwh: float = 0.0
    solar_wasted_kwh: float = 0.0
    battery_to_home_kwh: float = 0.0
    home_kwh: float = 0.0
    important_kwh: float = 0.0
    unserved_important_kwh: float = 0.0
    unserved_flexible_kwh: float = 0.0
    grid_on_hours: float = 0.0
    lowest_soc: float = 1.0
    cycle_kwh: dict[int, float] = field(default_factory=dict)


@dataclass
class Device:
    device_id: str
    controller_name: str = "normal_home"
    kind: str = "unknown"
    scenario: str | None = None
    start: pd.Timestamp | None = None
    days: int | None = None
    step_minutes: int = 15
    steps: int | None = None
    status: str = "idle"  # idle / running / paused / finished / stopped
    speed: float | None = 3600.0
    paused: bool = False
    stop: bool = False
    profile: dict | None = None
    tariff: Tariff | None = None
    totals: Totals = field(default_factory=Totals)
    history: deque = field(default_factory=lambda: deque(maxlen=HISTORY_STEPS))
    decisions: deque = field(default_factory=lambda: deque(maxlen=DECISIONS_KEPT))
    summary: dict | None = None
    step: int = 0
    controller: object = None
    controls: dict = field(default_factory=default_controls)
    step_token: int = 0  # raised by one for every "one step" press while paused
    settings: dict = field(default_factory=dict)  # start settings of this run

    def __post_init__(self) -> None:
        self.controller = make_controller(self.controller_name)

    # ------------------------------------------------------------ what the dashboard sees
    def sim_control(self) -> dict:
        return {"speed": self.speed, "paused": self.paused, "stop": self.stop, "step_token": self.step_token,
                "controls": self.controls}

    def run_info(self) -> dict:
        return {
            "device_id": self.device_id,
            "kind": self.kind,
            "status": self.status,
            "scenario": self.scenario,
            "controller": self.controller_name,
            "start": None if self.start is None else self.start.isoformat(),
            "days": self.days,
            "step": self.step,
            "steps": self.steps,
            "speed": self.speed,
            "paused": self.paused,
            "summary": self.summary,
            "settings": self.settings,
        }

    def totals_info(self) -> dict:
        t = self.totals
        cycle = max(t.cycle_kwh) if t.cycle_kwh else 0
        cycle_kwh = t.cycle_kwh.get(cycle, 0.0)
        bills = {c: self.tariff.cost(k) for c, k in t.cycle_kwh.items()} if self.tariff else {}
        return plain({
            "steps": t.steps,
            "hours": t.hours,
            "grid_kwh": t.grid_kwh,
            "grid_to_battery_kwh": t.grid_to_battery_kwh,
            "solar_kwh": t.solar_kwh,
            "solar_used_kwh": t.solar_used_kwh,
            "solar_wasted_kwh": t.solar_wasted_kwh,
            "solar_used_pct": 100 * t.solar_used_kwh / t.solar_kwh if t.solar_kwh > 0 else None,
            "battery_to_home_kwh": t.battery_to_home_kwh,
            "home_kwh": t.home_kwh,
            "important_served_pct": (100 * (1 - t.unserved_important_kwh / t.important_kwh)
                                     if t.important_kwh > 0 else None),
            "unserved_important_kwh": t.unserved_important_kwh,
            "unserved_flexible_kwh": t.unserved_flexible_kwh,
            "grid_on_hours": t.grid_on_hours,
            "lowest_soc": t.lowest_soc if t.steps else None,
            "cycle": cycle,
            "cycle_kwh": cycle_kwh,
            "bill_cycle": bills.get(cycle, 0.0),
            "bill_total": sum(bills.values()),
            "currency": self.tariff.currency if self.tariff else "",
        })

    def snapshot(self) -> dict:
        return {
            "type": "snapshot",
            "run": self.run_info(),
            "profile": self.profile,
            "totals": self.totals_info(),
            "history": list(self.history),
            "decisions": list(self.decisions),
            "controllers": sorted(CONTROLLERS),
            "controls": self.controls,
        }

    # ------------------------------------------------------------ the person's controls
    def device_names(self) -> set[str]:
        if not self.profile:
            return set()
        return {d["name"] for d in self.profile["important_devices"] + self.profile["flexible_devices"]}

    def change_controls(self, patch: dict) -> list[str]:
        """Apply a change from the dashboard. Returns what changed, in plain words, for the decisions list."""
        c = copy.deepcopy(self.controls)
        said: list[str] = []
        if patch.get("reset"):
            c = default_controls()
            c["set_soc_id"] = self.controls["set_soc_id"]
            said.append("all controls back to normal")
        known = self.device_names()
        for name, sw in (patch.get("devices") or {}).items():
            if known and name not in known:
                raise ValueError(f"Unknown device '{name}'.")
            cur = dict(c["devices"].get(name, {"mode": "auto", "power_w": None}))
            if sw.get("mode") is not None:
                cur["mode"] = sw["mode"]
                said.append(f"{_nice(name)} switched {cur['mode'].upper()}" if cur["mode"] != "auto"
                            else f"{_nice(name)} back to automatic")
            if sw.get("reset_power"):
                cur["power_w"] = None
                said.append(f"{_nice(name)} power back to normal")
            elif sw.get("power_w") is not None:
                cur["power_w"] = float(sw["power_w"])
                said.append(f"{_nice(name)} set to {cur['power_w']:.0f} W")
            if cur["mode"] == "auto" and cur["power_w"] is None:
                c["devices"].pop(name, None)
            else:
                c["devices"][name] = cur
        if patch.get("grid") is not None:
            c["grid"] = patch["grid"]
            said.append({"auto": "grid follows the rationing again", "on": "grid forced ON",
                         "off": "power cut forced (grid OFF)"}[patch["grid"]])
        for key, words in (("sun_pct", "sun at {:.0f}%"), ("load_pct", "important devices at {:.0f}% of normal")):
            if patch.get(key) is not None:
                c[key] = float(patch[key])
                said.append(words.format(c[key]))
        for key, words in (("pv_breaker", "panel breaker"), ("battery_breaker", "battery breaker"),
                           ("grid_breaker", "grid breaker")):
            if patch.get(key) is not None:
                c[key] = bool(patch[key])
                said.append(f"{words} {'closed (ON)' if c[key] else 'opened (OFF)'}")
        if patch.get("battery_pct") is not None:
            c["set_soc"] = float(patch["battery_pct"]) / 100.0
            c["set_soc_id"] += 1
            said.append(f"battery set to {patch['battery_pct']:.0f}%")
        b = c["brain"]
        if patch.get("brain_grid_charge") is not None:
            b["grid_charge"] = patch["brain_grid_charge"]
            said.append({"auto": "grid charging: the brain decides", "force": "grid charging forced ON",
                         "never": "grid charging forbidden"}[b["grid_charge"]])
        if patch.get("brain_grid_charge_w") is not None:
            b["grid_charge_w"] = float(patch["brain_grid_charge_w"])
        if patch.get("brain_home_supply") is not None:
            b["home_supply"] = patch["brain_home_supply"]
            said.append({"auto": "home supply: the brain decides", "grid": "home runs from the grid when it is on",
                         "battery": "home runs from sun + battery even when the grid is on"}[b["home_supply"]])
        Controls.from_dict(c)  # raises ValueError if anything is out of range
        self.controls = c
        if said:
            when = self.history[-1]["time"] if self.history else None
            self.decisions.append({"time": when, "reason": "You: " + "; ".join(said) + ".", "manual": True})
        return said

    # ------------------------------------------------------------ device messages
    def hello(self, info: dict) -> None:
        """A device (re)connects with its run settings: start fresh."""
        self.kind = info.get("kind", "unknown")
        self.scenario = info.get("scenario")
        self.start = pd.Timestamp(info["start"]) if info.get("start") else None
        self.days = info.get("days")
        self.step_minutes = int(info.get("step_minutes", 15))
        self.steps = info.get("steps")
        # a simulator sends its home's facts; a real device's home is looked up from its settings file
        self.profile = info.get("profile") or (home_profile(self.scenario) if self.scenario else None)
        self.tariff = Tariff.from_dict(self.profile["tariff"]) if self.profile else None
        self.totals = Totals()
        self.history.clear()
        self.decisions.clear()
        self.summary = None
        self.step = 0
        self.stop = False
        self.status = "paused" if self.paused else "running"
        self.controller = make_controller(self.controller_name)  # a fresh brain for a fresh run

    def decide(self, obs: Observation) -> Decision:
        """The brain's decision, then the person's overrides from the dashboard (if any)."""
        d = self.controller.decide(obs)
        b = self.controls.get("brain") or {}
        notes = []
        if b.get("grid_charge") == "force":
            w = min(b.get("grid_charge_w") or obs.grid_charger_max_w, obs.grid_charger_max_w)
            if obs.grid_available and d.grid_charge_w != w:
                notes.append(f"charge from the grid at {w:.0f} W")
            d = replace(d, grid_charge_w=w)
        elif b.get("grid_charge") == "never":
            if d.grid_charge_w > 0:
                notes.append("no charging from the grid")
            d = replace(d, grid_charge_w=0.0)
        supply = b.get("home_supply", "auto")
        if supply != "auto":
            use_grid = supply == "grid"
            if obs.grid_available and d.use_grid_for_loads != use_grid:
                notes.append("home on the grid" if use_grid else "home on sun + battery")
            d = replace(d, use_grid_for_loads=use_grid)
        if notes:
            d = replace(d, reason=f"{d.reason} Your override: {', '.join(notes)}.")
        return d

    def reading(self, r: dict) -> dict:
        """Add one step's measurements to the totals and the history; returns the frame for the dashboard."""
        t = self.totals
        dt = self.step_minutes / 60.0
        kwh = lambda w: float(w) * dt / 1000.0  # noqa: E731
        time = pd.Timestamp(r["time"])
        t.steps += 1
        t.hours += dt
        t.grid_kwh += kwh(r["grid_w"])
        t.grid_to_battery_kwh += kwh(r["grid_to_battery_w"])
        t.solar_kwh += kwh(r["solar_w"])
        t.solar_used_kwh += kwh(r["solar_to_home_w"] + r["solar_to_battery_w"])
        t.solar_wasted_kwh += kwh(r["solar_wasted_w"])
        t.battery_to_home_kwh += kwh(r["battery_to_home_w"])
        t.home_kwh += kwh(r["important_w"] + r["flexible_w"] - r["unserved_important_w"])
        t.important_kwh += kwh(r["important_w"])
        t.unserved_important_kwh += kwh(r["unserved_important_w"])
        t.unserved_flexible_kwh += kwh(r["unserved_flexible_w"])
        t.grid_on_hours += dt if r["grid_available"] else 0.0
        t.lowest_soc = min(t.lowest_soc, float(r["soc"]))
        cycle_days = self.tariff.cycle_days if self.tariff else 60
        origin = self.start if self.start is not None else time
        cycle = int((time - origin) // pd.Timedelta(days=cycle_days))
        t.cycle_kwh[cycle] = t.cycle_kwh.get(cycle, 0.0) + kwh(r["grid_w"])

        self.step = int(r.get("step", self.step + 1))
        frame = plain(r)
        self.history.append(frame)
        reason = r.get("reason", "")
        if not self.decisions or self.decisions[-1]["reason"] != reason:
            self.decisions.append({"time": frame["time"], "reason": reason, "decision": frame.get("decision")})
        return frame

    def finished(self, summary: dict) -> None:
        self.summary = summary
        self.status = "finished"


def _nice(name: str) -> str:
    return name.replace("_and_", " & ").replace("_", " ")


class Hub:
    """All devices plus the dashboards watching them (WebSocket)."""

    def __init__(self) -> None:
        self.devices: dict[str, Device] = {}
        self.watchers: set[WebSocket] = set()

    def device(self, device_id: str) -> Device:
        if device_id not in self.devices:
            self.devices[device_id] = Device(device_id)
        return self.devices[device_id]

    async def broadcast(self, message: dict) -> None:
        dead = []
        for ws in list(self.watchers):
            try:
                await ws.send_json(message)
            except Exception:  # a closed tab
                dead.append(ws)
        for ws in dead:
            self.watchers.discard(ws)

    def command_reply(self, dev: Device, decision: Decision) -> dict:
        return {"command": decision_to_dict(decision), "controller": dev.controller_name, "sim": dev.sim_control()}
