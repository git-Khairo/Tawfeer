"""Scenario files: every setting of a simulated home lives in one YAML file (no code changes needed)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from core.tariff import Tariff
from simulator.battery import Battery
from simulator.grid import RationingPattern
from simulator.loads import FlexibleDevice, ImportantDevice
from simulator.solar import SKY_TYPES, PVSystem


@dataclass(frozen=True)
class BatteryConfig:
    capacity_wh: float
    initial_soc: float
    min_soc: float
    max_soc: float
    max_charge_w: float
    max_discharge_w: float
    charge_efficiency: float = 0.95
    discharge_efficiency: float = 0.95

    def build(self) -> Battery:
        return Battery(
            capacity_wh=self.capacity_wh,
            soc=self.initial_soc,
            min_soc=self.min_soc,
            max_soc=self.max_soc,
            max_charge_w=self.max_charge_w,
            max_discharge_w=self.max_discharge_w,
            charge_efficiency=self.charge_efficiency,
            discharge_efficiency=self.discharge_efficiency,
        )


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str
    latitude: float
    longitude: float
    utc_offset_hours: float
    start: pd.Timestamp
    days: int
    step_minutes: int
    seed: int
    weather_source: str  # "csv" (real weather) or "synthetic" (clear-sky model + random clouds)
    weather_path: str | None
    sky: str  # for synthetic weather: sunny / mixed / cloudy
    pv: PVSystem
    battery: BatteryConfig
    grid_charger_max_w: float
    grid_pattern: RationingPattern | None
    grid_log: str | None
    important_devices: tuple[ImportantDevice, ...]
    flexible_devices: tuple[FlexibleDevice, ...]
    tariff: Tariff
    grid_max_w: float | None = None  # most power the grid can give in total (home + charging); None = no limit
    grid_charger_efficiency: float = 1.0  # share of the metered grid energy that reaches the battery
    grid_loads_via_charger: bool = False  # True = devices get grid power only through the charger (12V model)
    circuit: dict = field(default_factory=dict, compare=False)  # circuit picture + sensor model (not the energy model)

    @property
    def step_hours(self) -> float:
        return self.step_minutes / 60.0

    @property
    def end(self) -> pd.Timestamp:
        return self.start + pd.Timedelta(days=self.days)

    def validate(self) -> None:
        if self.days < 1:
            raise ValueError("days must be at least 1.")
        if self.step_minutes <= 0 or (24 * 60) % self.step_minutes:
            raise ValueError("step_minutes must divide one day evenly (e.g. 5, 10, 15, 30, 60).")
        if self.weather_source not in ("csv", "synthetic"):
            raise ValueError("weather.source must be 'csv' or 'synthetic'.")
        if self.weather_source == "csv" and not self.weather_path:
            raise ValueError("weather.path is required when weather.source is 'csv'.")
        if self.sky not in SKY_TYPES:
            raise ValueError(f"weather.sky must be one of: {', '.join(SKY_TYPES)}")
        if self.grid_pattern is None and not self.grid_log:
            raise ValueError("grid needs a 'pattern' or a 'log'.")
        if self.grid_charger_max_w < 0:
            raise ValueError("grid.charger_max_w cannot be negative.")
        if self.grid_max_w is not None and self.grid_max_w <= 0:
            raise ValueError("grid.max_w must be positive (or left out for no limit).")
        if not 0 < self.grid_charger_efficiency <= 1:
            raise ValueError("grid.charger_efficiency must be in (0, 1].")
        names = [d.name for d in self.important_devices] + [d.name for d in self.flexible_devices]
        if len(names) != len(set(names)):
            raise ValueError("Device names must be unique.")
        self.battery.build()  # raises if the battery settings are invalid


def scenario_from_dict(data: dict[str, Any], **overrides: Any) -> Scenario:
    """Build a Scenario from a dict (the YAML content). Overrides: start, days, seed, weather_source, sky."""
    loc, period, weather, grid = data["location"], data["period"], data.get("weather", {}), data["grid"]
    pattern = grid.get("pattern")
    scenario = Scenario(
        name=data["name"],
        description=data.get("description", ""),
        latitude=float(loc["latitude"]),
        longitude=float(loc["longitude"]),
        utc_offset_hours=float(loc.get("utc_offset_hours", 3)),
        start=pd.Timestamp(period["start"]),
        days=int(period.get("days", 30)),
        step_minutes=int(period.get("step_minutes", 15)),
        seed=int(data.get("seed", 1)),
        weather_source=weather.get("source", "synthetic"),
        weather_path=weather.get("path"),
        sky=weather.get("sky", "mixed"),
        pv=PVSystem(**data["solar_panels"]),
        battery=BatteryConfig(**data["battery"]),
        grid_charger_max_w=float(grid.get("charger_max_w", 0)),
        grid_pattern=RationingPattern(**pattern) if pattern else None,
        grid_log=grid.get("log"),
        important_devices=tuple(
            ImportantDevice(d["name"], float(d["power_w"]), tuple(tuple(w) for w in d.get("windows", [[0, 24]])))
            for d in data.get("important_devices", [])
        ),
        flexible_devices=tuple(FlexibleDevice(**d) for d in data.get("flexible_devices", [])),
        tariff=Tariff.from_dict(data["tariff"]),
        grid_max_w=float(grid["max_w"]) if grid.get("max_w") is not None else None,
        grid_charger_efficiency=float(grid.get("charger_efficiency", 1.0)),
        grid_loads_via_charger=bool(grid.get("loads_via_charger", False)),
        circuit=dict(data.get("circuit") or {}),
    )
    clean = {k: v for k, v in overrides.items() if v is not None}
    if "start" in clean:
        clean["start"] = pd.Timestamp(clean["start"])
    scenario = replace(scenario, **clean)
    scenario.validate()
    return scenario


# Settings the dashboard may change before a run (name -> where it lives in the YAML, and a scale).
SETTINGS = {
    "battery_start_pct": (("battery", "initial_soc"), 0.01),
    "battery_min_pct": (("battery", "min_soc"), 0.01),
    "battery_wh": (("battery", "capacity_wh"), 1.0),
    "pv_w": (("solar_panels", "rated_w"), 1.0),
    "charger_w": (("grid", "charger_max_w"), 1.0),
    "grid_on_hours": (("grid", "pattern", "on_hours"), 1.0),
    "grid_off_hours": (("grid", "pattern", "off_hours"), 1.0),
    "grid_skip_pct": (("grid", "pattern", "skip_probability"), 0.01),
}


def apply_settings(data: dict[str, Any], settings: dict[str, Any] | None) -> dict[str, Any]:
    """A copy of the YAML content with the dashboard's start settings put in (see SETTINGS)."""
    import copy

    out = copy.deepcopy(data)
    for name, value in (settings or {}).items():
        if value is None:
            continue
        if name not in SETTINGS:
            raise ValueError(f"Unknown setting '{name}'. Known: {', '.join(SETTINGS)}")
        path, scale = SETTINGS[name]
        if path[:2] == ("grid", "pattern") and not out["grid"].get("pattern"):
            raise ValueError("This home uses a real grid log, so its grid hours cannot be changed.")
        node = out
        for key in path[:-1]:
            node = node.setdefault(key, {})
        node[path[-1]] = float(value) * scale
    return out


def load_scenario(path: str | Path, settings: dict[str, Any] | None = None, **overrides: Any) -> Scenario:
    with open(path, encoding="utf-8") as f:
        return scenario_from_dict(apply_settings(yaml.safe_load(f), settings), **overrides)
