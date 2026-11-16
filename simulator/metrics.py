"""Headline numbers of a simulation run: the bill, grid energy, wasted sun, comfort, battery."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

if TYPE_CHECKING:
    from simulator.config import Scenario


def summarize(log: pd.DataFrame, jobs: pd.DataFrame, scenario: "Scenario", controller: str) -> dict:
    dt = scenario.step_hours
    days = scenario.days
    tariff = scenario.tariff

    def kwh(col: str) -> float:
        return float(log[col].sum() * dt / 1000.0)

    grid_kwh = kwh("grid_w")
    solar_available = kwh("solar_w")
    solar_used = kwh("solar_to_home_w") + kwh("solar_to_battery_w")
    capacity_kwh = scenario.battery.capacity_wh / 1000.0
    battery_in_kwh = kwh("solar_to_battery_w") + kwh("grid_to_battery_w")
    delays = jobs["start_delay_h"].dropna() if len(jobs) else pd.Series(dtype=float)

    summary = {
        "scenario": scenario.name,
        "controller": controller,
        "start": f"{scenario.start:%Y-%m-%d}",
        "days": days,
        "seed": scenario.seed,
        "weather": scenario.weather_source if scenario.weather_source == "csv" else f"synthetic ({scenario.sky})",
        # money
        "grid_kwh": grid_kwh,
        "grid_kwh_per_day": grid_kwh / days,
        "bill_for_period_syp": tariff.cost(grid_kwh, days),
        "bill_per_cycle_syp": tariff.cost(grid_kwh / days * tariff.cycle_days),
        "tariff_is_placeholder": tariff.placeholder,
        # where the grid energy went
        "grid_to_home_kwh": kwh("grid_to_home_w"),
        "grid_to_battery_kwh": kwh("grid_to_battery_w"),
        "grid_hours_per_day": float(log["grid_available"].sum() * dt / days),
        # sun
        "solar_available_kwh": solar_available,
        "solar_used_kwh": solar_used,
        "solar_wasted_kwh": kwh("solar_wasted_w"),
        "solar_utilization_pct": 100.0 * solar_used / solar_available if solar_available > 0 else np.nan,
        # comfort
        "home_energy_kwh": kwh("important_w") + kwh("flexible_w"),
        "important_unserved_kwh": kwh("unserved_important_w"),
        "important_uptime_pct": 100.0 * float((log["unserved_important_w"] <= 1e-6).mean()),
        "flexible_jobs": int(len(jobs)),
        "flexible_jobs_completed": int((jobs["unmet_wh"] <= 1e-6).sum()) if len(jobs) else 0,
        "flexible_unmet_kwh": float(jobs["unmet_wh"].sum() / 1000.0) if len(jobs) else 0.0,
        "flexible_avg_start_delay_h": float(delays.mean()) if len(delays) else 0.0,
        # battery
        "battery_min_soc_pct": 100.0 * float(log["soc"].min()),
        "battery_cycles": battery_in_kwh / capacity_kwh if capacity_kwh > 0 else np.nan,
    }
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in summary.items()}
