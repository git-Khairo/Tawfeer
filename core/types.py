"""What the brain sees (Observation) and what it decides (Decision)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class FlexibleJob:
    """A flexible device job that still has to run, e.g. "heat water for 2 hours today"."""

    name: str  # unique id of this job, e.g. "water_heater@2024-01-03"
    device: str  # device name, e.g. "water_heater"
    power_w: float  # power while running
    remaining_wh: float  # energy still needed to finish the job
    earliest: datetime  # the job may not start before this time
    deadline: datetime  # the job must be finished by this time
    preferred_start: datetime  # when the family would normally start it


@dataclass(frozen=True)
class Observation:
    """Everything the brain knows at one moment (one 15-minute step)."""

    time: datetime  # start of this step (local time)
    step_hours: float  # length of one step, e.g. 0.25
    solar_w: float  # solar power available now
    important_load_w: float  # power the important devices need now
    grid_available: bool  # is government electricity on now?
    battery_soc: float  # battery level, 0..1
    battery_capacity_wh: float
    battery_min_soc: float
    battery_max_soc: float
    grid_charger_max_w: float  # how fast the inverter can charge the battery from the grid
    jobs: tuple[FlexibleJob, ...]  # flexible jobs that may run now
    cycle_grid_kwh: float  # grid energy used so far in this 2-month billing cycle


@dataclass(frozen=True)
class Decision:
    """What the brain decides for the next step, and why (in plain words)."""

    grid_charge_w: float = 0.0  # charge the battery from the grid at this power (ignored if no grid)
    use_grid_for_loads: bool = True  # when the grid is on, run the home from the grid (True) or the battery (False)
    run_jobs: frozenset[str] = frozenset()  # names of flexible jobs to run now
    reason: str = ""
