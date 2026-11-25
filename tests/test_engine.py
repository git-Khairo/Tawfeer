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
    assert np.allclose(log.grid_w, log.grid_to_home_w + log.grid_to_battery_w + log.grid_loss_w)
    assert (log.grid_loss_w >= -TOL).all()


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
    assert res.summary["flexible_avg_moved_h"] == 0
    assert res.summary["flexible_jobs_completed"] == res.summary["flexible_jobs"]


def test_test_home_really_has_power_cuts(scenario_dict):
    # the shared test home must exercise power cuts, or the checks above prove little
    res = run(scenario_dict)
    assert 4 <= res.summary["grid_hours_per_day"] <= 11
    assert (~res.log.grid_available).any() and res.log.battery_to_home_w.max() > 0


def test_moving_jobs_early_is_not_counted_as_negative_delay(scenario_dict):
    class Noon:
        name = "noon"

        def decide(self, obs):
            return Decision(run_jobs=frozenset(j.name for j in obs.jobs if obs.time.hour >= 12))

    s = run(scenario_dict, controller=Noon()).summary
    assert s["flexible_avg_late_start_h"] == 0
    assert s["flexible_avg_moved_h"] > 5  # 19:00 and 18:00 jobs moved to 12:00


def test_important_devices_are_served_before_flexible_ones(scenario_dict):
    scenario_dict["grid"]["pattern"] = {"on_hours": 0, "off_hours": 1}  # no grid
    scenario_dict["solar_panels"]["rated_w"] = 0  # no sun
    scenario_dict["battery"]["initial_soc"] = 0.3

    class AlwaysRun:
        name = "always_run"

        def decide(self, obs):
            return Decision(use_grid_for_loads=False, run_jobs=frozenset(j.name for j in obs.jobs))

    log = run(scenario_dict, controller=AlwaysRun(), days=2).log
    short = log.unserved_flexible_w > 1e-6
    assert short.any()
    # whenever something is short, the flexible devices lose power before any important device does
    assert (log.loc[log.unserved_important_w > 1e-6, "flexible_w"] < 1e-6).all()


def test_a_job_that_cannot_be_paused_runs_to_the_end(scenario_dict):
    scenario_dict["flexible_devices"][1]["interruptible"] = False  # washing machine
    scenario_dict["grid"]["pattern"] = {"on_hours": 1, "off_hours": 0}  # plenty of power

    class OnOff:
        name = "on_off"

        def decide(self, obs):  # asks for the jobs only every second step
            on = (obs.time.minute // 15) % 2 == 0
            return Decision(run_jobs=frozenset(j.name for j in obs.jobs if on and obs.time.hour >= 9))

    res = run(scenario_dict, controller=OnOff())
    washes = res.jobs[res.jobs.device == "washing_machine"]
    assert len(washes) and (washes.unmet_wh < 1e-6).all()
    span_h = (washes.finished - washes.first_run).dt.total_seconds() / 3600
    assert np.allclose(span_h, 1.5)  # ran without a pause
    heaters = res.jobs[res.jobs.device == "water_heater"]
    assert ((heaters.finished - heaters.first_run).dt.total_seconds() / 3600 > 2).all()  # this one was paused


@pytest.mark.parametrize("max_w", [None, 1500, 300])
def test_energy_balance_with_and_without_a_grid_limit(scenario_dict, max_w):
    scenario_dict["grid"]["max_w"] = max_w
    log = run(scenario_dict).log
    supply = log.solar_to_home_w + log.battery_to_home_w + log.grid_to_home_w
    assert np.allclose(supply, log.important_w + log.flexible_w, atol=1e-5)
    if max_w:
        assert (log.grid_to_home_w + log.grid_to_battery_w).max() <= max_w + TOL
        # where the limit binds, the battery covers the rest of the home while the grid is on
        on = log.grid_available
        assert log.loc[on, "battery_to_home_w"].max() > 0
        assert (log.loc[log.unserved_important_w > 1e-6, "flexible_w"] < 1e-6).all()


def test_charger_loss_is_billed_but_does_not_reach_the_battery(scenario_dict):
    scenario_dict["grid"]["charger_efficiency"] = 0.8
    log = run(scenario_dict).log
    assert np.allclose(log.grid_loss_w, log.grid_to_battery_w * (1 / 0.8 - 1))


def test_grid_reaches_the_devices_only_through_the_charger(scenario_dict):
    scenario_dict["grid"].update(loads_via_charger=True, max_w=2400)

    class LoadsOnlyNoCharge:
        name = "loads_only"

        def decide(self, obs):  # asks for "grid runs the home, no charging": the 12V wiring cannot do it
            return Decision(grid_charge_w=0.0, use_grid_for_loads=True)

    class ChargerOff:
        name = "charger_off"

        def decide(self, obs):
            return Decision(grid_charge_w=0.0, use_grid_for_loads=False)

    on = run(scenario_dict, controller=LoadsOnlyNoCharge()).log
    full = on.soc >= 1 - 1e-9
    # with the charger on, whatever the devices leave over goes into the battery
    assert on.loc[on.grid_available & ~full.shift(1, fill_value=False), "grid_to_battery_w"].max() > 0
    off = run(scenario_dict, controller=ChargerOff()).log
    assert off.grid_w.max() == 0  # charger off: no grid power at all, not even for the devices


def test_a_job_that_cannot_be_paused_is_not_started_too_late(scenario_dict):
    scenario_dict["flexible_devices"][1]["interruptible"] = False  # washing machine, 1.5 h, deadline 22:00
    scenario_dict["grid"]["pattern"] = {"on_hours": 1, "off_hours": 0}

    class Late:
        name = "late"

        def decide(self, obs):
            return Decision(run_jobs=frozenset(j.name for j in obs.jobs if obs.time.hour * 60 + obs.time.minute >= 21 * 60))

    res = run(scenario_dict, controller=Late())
    washes = res.jobs[res.jobs.device == "washing_machine"]
    assert washes.first_run.isna().all()  # 21:00 is too late for a 1.5 h programme that must end by 22:00
    assert (washes.unmet_wh > 0).all() and (washes.late_finish_h > 0).all()


def test_a_started_job_that_cannot_be_paused_gets_power_first(scenario_dict):
    scenario_dict["flexible_devices"][1]["interruptible"] = False
    scenario_dict["grid"]["pattern"] = {"on_hours": 0, "off_hours": 1}
    scenario_dict["solar_panels"]["rated_w"] = 0
    scenario_dict["battery"].update(initial_soc=1.0, max_discharge_w=800)

    class WasherThenHeater:
        name = "washer_then_heater"

        def decide(self, obs):
            return Decision(use_grid_for_loads=False, run_jobs=frozenset(
                j.name for j in obs.jobs if (j.device == "washing_machine" and obs.time.hour >= 8)
                or (j.device == "water_heater" and obs.time.hour >= 9)))

    res = run(scenario_dict, controller=WasherThenHeater(), days=1)
    wash = res.jobs[res.jobs.device == "washing_machine"].iloc[0]
    assert (wash.finished - wash.first_run) == pd.Timedelta(hours=1.5)  # the heater waits, the wash does not


def test_longer_run_keeps_the_same_devices_and_grid(scenario_dict):
    short = run(scenario_dict, days=7).log
    long = run(scenario_dict, days=14).log.iloc[: len(short)]
    assert np.allclose(short.important_w, long.important_w)
    assert (short.grid_available == long.grid_available).all()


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
