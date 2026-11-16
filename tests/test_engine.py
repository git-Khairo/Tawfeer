"""Checks on the whole simulator: energy is never created or lost by mistake."""

import numpy as np
import pandas as pd
import pytest

from core.controllers import NormalHomeController
from core.types import Decision
from simulator.config import scenario_from_dict
from simulator.environment import Simulator

TOL = 1e-6


def run(scenario_dict, controller=None, **overrides):
    sc = scenario_from_dict(scenario_dict, **overrides)
    return Simulator(sc, controller or NormalHomeController()).run()


def test_sun_is_fully_accounted_for(scenario_dict):
    log = run(scenario_dict).log
    used = log.solar_to_home_w + log.solar_to_battery_w + log.solar_wasted_w
    assert np.allclose(used, log.solar_w, atol=TOL)


def test_home_demand_is_served_or_counted_as_unserved(scenario_dict):
    log = run(scenario_dict).log
    supply = log.solar_to_home_w + log.battery_to_home_w + log.grid_to_home_w
    demand = log.important_w + log.flexible_w
    assert np.allclose(supply, demand, atol=1e-5)
    assert np.allclose(log.flexible_w + log.unserved_flexible_w, log.flexible_requested_w, atol=1e-5)


def test_battery_energy_balance(scenario_dict):
    res = run(scenario_dict)
    log, sc = res.log, res.scenario
    dt, b = sc.step_hours, sc.battery
    energy = log.soc * b.capacity_wh
    before = energy.shift(1, fill_value=b.initial_soc * b.capacity_wh)
    expected = (before + (log.solar_to_battery_w + log.grid_to_battery_w) * dt * b.charge_efficiency
                - log.battery_to_home_w * dt / b.discharge_efficiency)
    assert np.allclose(energy, expected, atol=1e-4)


def test_battery_stays_within_limits(scenario_dict):
    res = run(scenario_dict, days=14)
    b = res.scenario.battery
    assert res.log.soc.min() >= b.min_soc - TOL
    assert res.log.soc.max() <= b.max_soc + TOL


def test_no_grid_energy_when_grid_is_off(scenario_dict):
    log = run(scenario_dict).log
    assert (log.loc[~log.grid_available, "grid_w"] == 0).all()
    assert np.allclose(log.grid_w, log.grid_to_home_w + log.grid_to_battery_w)


def test_charger_and_battery_limits_respected(scenario_dict):
    res = run(scenario_dict)
    log, sc = res.log, res.scenario
    assert log.grid_to_battery_w.max() <= sc.grid_charger_max_w + TOL
    assert (log.solar_to_battery_w + log.grid_to_battery_w).max() <= sc.battery.max_charge_w + TOL


def test_normal_home_keeps_important_devices_on_with_enough_grid(scenario_dict):
    scenario_dict["grid"]["pattern"] = {"on_hours": 1, "off_hours": 0}  # grid always on
    res = run(scenario_dict)
    assert res.summary["important_uptime_pct"] == 100
    assert res.summary["flexible_unmet_kwh"] == 0
    assert res.log.soc.iloc[-1] == pytest.approx(1.0)  # always charged to full


def test_normal_home_runs_jobs_at_preferred_time(scenario_dict):
    res = run(scenario_dict)
    assert (res.jobs.start_delay_h.dropna().abs() < 1e-9).all()
    assert res.summary["flexible_jobs_completed"] == res.summary["flexible_jobs"]


def test_blackout_is_detected_when_everything_is_empty(scenario_dict):
    scenario_dict["grid"]["pattern"] = {"on_hours": 0, "off_hours": 1}  # no grid at all
    scenario_dict["solar_panels"]["rated_w"] = 0  # no sun
    scenario_dict["battery"]["initial_soc"] = 0.2
    res = run(scenario_dict, days=2)
    assert res.summary["important_unserved_kwh"] > 0
    assert res.summary["important_uptime_pct"] < 100
    assert res.summary["grid_kwh"] == 0


def test_same_seed_gives_identical_runs(scenario_dict):
    a, b = run(scenario_dict).log, run(scenario_dict).log
    pd.testing.assert_frame_equal(a, b)
    c = run(scenario_dict, seed=99).log
    assert not a.grid_available.equals(c.grid_available)


def test_brain_cannot_charge_from_a_grid_that_is_off(scenario_dict):
    class Greedy:
        name = "greedy"

        def decide(self, obs):
            return Decision(grid_charge_w=1e9, use_grid_for_loads=True, run_jobs=frozenset())

    log = run(scenario_dict, controller=Greedy()).log
    assert (log.loc[~log.grid_available, "grid_to_battery_w"] == 0).all()


def test_jobs_never_run_outside_their_window(scenario_dict):
    class AlwaysRun:
        name = "always_run"

        def decide(self, obs):
            return Decision(run_jobs=frozenset(j.name for j in obs.jobs))

    res = run(scenario_dict, controller=AlwaysRun())
    for job in res.jobs.itertuples():
        if pd.notna(job.first_run):
            assert job.first_run >= job.earliest
        if pd.notna(job.finished):
            assert job.finished <= job.deadline
