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
    bill_for_period, bill_per_cycle = _bills(log, scenario)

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
        "bill_for_period_syp": bill_for_period,
        "bill_per_cycle_syp": bill_per_cycle,
        "tariff_is_placeholder": tariff.placeholder,
        "currency": tariff.currency,
        # where the grid energy went
        "grid_to_home_kwh": kwh("grid_to_home_w"),
        "grid_to_battery_kwh": kwh("grid_to_battery_w"),
        "grid_for_charging_kwh": grid_kwh - kwh("grid_to_home_w"),  # metered, with the charger's loss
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
        # signed delays would let early starts cancel late ones, so report them apart
        "flexible_avg_late_start_h": float(delays.clip(lower=0).mean()) if len(delays) else 0.0,
        "flexible_avg_moved_h": float(delays.abs().mean()) if len(delays) else 0.0,
        "flexible_avg_late_finish_h": float(jobs["late_finish_h"].mean()) if len(jobs) else 0.0,
        # battery
        "battery_min_soc_pct": 100.0 * float(log["soc"].min()),
        "battery_cycles": battery_in_kwh / capacity_kwh if capacity_kwh > 0 else np.nan,
    }
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in summary.items()}


def _bills(log: pd.DataFrame, scenario: "Scenario") -> tuple[float, float]:
    """Bill each 2-month cycle on its own (price levels restart every cycle).

    Returns (bill for the whole run, bill per cycle). A last, shorter cycle gets price levels scaled to its
    length. Bill per cycle is the average of the full cycles, or, for runs shorter than one cycle, the run
    stretched to a full cycle.
    """
    tariff, dt = scenario.tariff, scenario.step_hours
    steps_per_cycle = round(tariff.cycle_days * 24 / dt)
    cycle = np.arange(len(log)) // steps_per_cycle
    kwh_per_cycle = (log["grid_w"].to_numpy() * dt / 1000.0)
    total, full_bills = 0.0, []
    for c in np.unique(cycle):
        part = cycle == c
        kwh_c = float(kwh_per_cycle[part].sum())
        if part.sum() == steps_per_cycle:
            bill = tariff.cost(kwh_c)
            full_bills.append(bill)
        else:
            bill = tariff.cost(kwh_c, part.sum() * dt / 24)
        total += bill
    if full_bills:
        per_cycle = float(np.mean(full_bills))
    else:
        days = len(log) * dt / 24
        per_cycle = tariff.cost(float(kwh_per_cycle.sum()) / days * tariff.cycle_days)
    return total, per_cycle
