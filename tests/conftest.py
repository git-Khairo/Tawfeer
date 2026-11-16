"""Shared test fixtures: a small home with synthetic weather (no internet or files needed)."""

from __future__ import annotations

import copy

import pytest

BASE = {
    "name": "test_home",
    "location": {"latitude": 33.51, "longitude": 36.29, "utc_offset_hours": 3},
    "period": {"start": "2024-01-01", "days": 7, "step_minutes": 15},
    "seed": 7,
    "weather": {"source": "synthetic", "sky": "mixed"},
    "solar_panels": {"rated_w": 4400, "derate": 0.8},
    "battery": {
        "capacity_wh": 10000,
        "initial_soc": 0.5,
        "min_soc": 0.15,
        "max_soc": 1.0,
        "max_charge_w": 5000,
        "max_discharge_w": 5000,
    },
    "grid": {"charger_max_w": 2400, "pattern": {"on_hours": 2, "off_hours": 4, "jitter_hours": 0.5}},
    "important_devices": [
        {"name": "fridge", "power_w": 120},
        {"name": "lights", "power_w": 180, "windows": [[17.5, 23.5], [5.5, 7]]},
    ],
    "flexible_devices": [
        {"name": "water_heater", "power_w": 2000, "hours_per_run": 2,
         "earliest_hour": 6, "deadline_hour": 23, "preferred_hour": 19},
        {"name": "washing_machine", "power_w": 500, "hours_per_run": 1.5, "every_days": 2,
         "earliest_hour": 8, "deadline_hour": 22, "preferred_hour": 18},
    ],
    "tariff": {"placeholder": True, "cycle_days": 60, "tiers": [
        {"up_to_kwh": 300, "price_per_kwh": 600}, {"up_to_kwh": None, "price_per_kwh": 1400}]},
}


@pytest.fixture
def scenario_dict():
    """A fresh copy of the base scenario that a test may change."""
    return copy.deepcopy(BASE)
