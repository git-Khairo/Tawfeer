"""Live controls: what the person at the dashboard changes while a live run is going.

Two kinds of control, kept apart on purpose:

- Things the real home also has: a switch (relay) on every device and the breakers for the panels, the
  battery and the grid. The real ESP32 will get the same switch commands.
- Things only a simulation can change: the weather (sun strength), a power cut or the grid coming back,
  a busier or quieter family (load %), and setting the battery level. These make "what if" tests possible.

A batch run (Simulator.run) never uses controls, so its results stay exactly the same. A live run with
the default controls also gives exactly the same numbers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

MODES = ("auto", "on", "off")  # auto = schedule (important) or brain (flexible); on/off = the person decides
GRID_MODES = ("auto", "on", "off")  # auto = the rationing pattern; on/off = force the grid on or cut it


@dataclass(frozen=True)
class DeviceSwitch:
    mode: str = "auto"
    power_w: float | None = None  # None = the device's power from the scenario file

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"Device mode must be one of {MODES}.")
        if self.power_w is not None and self.power_w < 0:
            raise ValueError("Device power cannot be negative.")

    @property
    def default(self) -> bool:
        return self.mode == "auto" and self.power_w is None


@dataclass(frozen=True)
class Controls:
    devices: dict[str, DeviceSwitch] = field(default_factory=dict)
    grid: str = "auto"
    sun_pct: float = 100.0  # 100 = the real weather; 0 = night; 150 = brighter than the real day
    load_pct: float = 100.0  # scales the important devices on their schedule
    pv_breaker: bool = True  # False = the panels are disconnected
    battery_breaker: bool = True  # False = the battery is disconnected (no charging, no discharging)
    grid_breaker: bool = True  # False = the home's grid breaker is open
    set_soc: float | None = None  # put the battery at this level (0..1) once
    set_soc_id: int = 0  # a new id applies set_soc again

    def __post_init__(self) -> None:
        if self.grid not in GRID_MODES:
            raise ValueError(f"grid must be one of {GRID_MODES}.")
        if not 0 <= self.sun_pct <= 200 or not 0 <= self.load_pct <= 300:
            raise ValueError("sun_pct must be 0..200 and load_pct 0..300.")
        if self.set_soc is not None and not 0 <= self.set_soc <= 1:
            raise ValueError("set_soc must be between 0 and 1.")

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "Controls":
        """Read the controls the backend sends. Unknown keys (e.g. the brain settings) are ignored."""
        data = data or {}
        devices = {
            name: DeviceSwitch(str(sw.get("mode", "auto")), None if sw.get("power_w") is None else float(sw["power_w"]))
            for name, sw in (data.get("devices") or {}).items()
        }
        return cls(
            devices=devices,
            grid=str(data.get("grid", "auto")),
            sun_pct=float(data.get("sun_pct", 100.0)),
            load_pct=float(data.get("load_pct", 100.0)),
            pv_breaker=bool(data.get("pv_breaker", True)),
            battery_breaker=bool(data.get("battery_breaker", True)),
            grid_breaker=bool(data.get("grid_breaker", True)),
            set_soc=None if data.get("set_soc") is None else float(data["set_soc"]),
            set_soc_id=int(data.get("set_soc_id", 0)),
        )

    def switch(self, name: str) -> DeviceSwitch:
        return self.devices.get(name, DeviceSwitch())

    def mode(self, name: str) -> str:
        return self.switch(name).mode

    @property
    def devices_default(self) -> bool:
        return self.load_pct == 100.0 and all(sw.default for sw in self.devices.values())
