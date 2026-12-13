"""Live controls (switches, breakers, sun, power cuts, battery level, brain overrides) and simulated sensors."""

import warnings

import pytest

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    from fastapi.testclient import TestClient

from backend.main import app, hub
from core.controllers import NormalHomeController
from core.types import Decision
from simulator.config import apply_settings, scenario_from_dict
from simulator.controls import Controls, DeviceSwitch
from simulator.environment import Simulator
from simulator.live import run_live
from simulator.sensors import battery_voltage, circuit_settings, read_sensors


@pytest.fixture
def home(scenario_dict):
    return scenario_from_dict(scenario_dict, days=2)


@pytest.fixture
def client():
    hub.devices.clear()
    hub.watchers.clear()
    with TestClient(app) as c:
        yield c
    hub.devices.clear()


def session_at(home, hour: float, controls: Controls | None = None):
    """A session moved forward (normal brain) to `hour` on the first day, with these controls from then on."""
    s = Simulator(home, NormalHomeController()).session()
    brain = NormalHomeController()
    while s.time.hour + s.time.minute / 60 < hour:
        s.step(brain.decide(s.observe()))
    if controls:
        s.controls = controls
    return s


def find_step(home, test, controls: Controls | None = None, start_hour: float = 0):
    """First step (from start_hour) where test(observation) is true, with these controls."""
    s = session_at(home, start_hour, controls)
    brain = NormalHomeController()
    while not s.done:
        obs = s.observe()
        if test(obs):
            return s, obs
        s.step(brain.decide(obs))
    raise AssertionError("no such step")


# ---------------------------------------------------------------- switches
def test_switching_an_important_device_off_removes_its_load(home):
    s = session_at(home, 19)
    normal = s.observe().important_load_w
    s.controls = Controls(devices={"lights": DeviceSwitch("off")})
    s._obs = None
    lights = s.devices_w["lights"][s.i]
    assert lights > 0
    assert s.observe().important_load_w == pytest.approx(normal - lights)
    s.step(Decision())
    assert s.devices_now(s.inputs.index[s.i - 1])["lights"] == 0.0


def test_switching_an_important_device_on_runs_it_outside_its_hours(home):
    s = session_at(home, 12, Controls(devices={"lights": DeviceSwitch("on", power_w=250)}))
    assert s.devices_w["lights"][s.i] == 0  # lights are normally off at noon
    assert s.observe().important_load_w == pytest.approx(s.devices_w["fridge"][s.i] + 250)


def test_a_flexible_device_switched_off_never_runs(home):
    off = Controls(devices={"water_heater": DeviceSwitch("off")})
    s = session_at(home, 0, off)
    brain = NormalHomeController()
    while not s.done:
        obs = s.observe()
        assert all(j.device != "water_heater" for j in obs.jobs), "the brain must not see it"
        everything = Decision(run_jobs=frozenset(j.name for j in s.active))  # even if asked to run it
        s.step(everything if s.i % 2 else brain.decide(obs))
        assert "water_heater" not in s.sim.last_flexible_w
    assert s.result().jobs.query("device == 'water_heater'")["done_wh"].sum() == 0


def test_a_flexible_device_switched_on_runs_now(home):
    on = Controls(devices={"water_heater": DeviceSwitch("on")})
    s, obs = find_step(home, lambda o: any(j.device == "water_heater" for j in o.jobs), on)
    assert obs.time.hour < 19  # long before its usual time
    s.step(Decision())  # the brain did not ask for it
    assert s.sim.last_flexible_w["water_heater"] > 0


def test_a_flexible_device_switched_on_with_no_job_is_extra_load(home):
    s = session_at(home, 3, Controls(devices={"water_heater": DeviceSwitch("on", power_w=1500)}))
    base = s.devices_w["fridge"][s.i] + s.devices_w["lights"][s.i]
    assert s.observe().important_load_w == pytest.approx(base + 1500)
    assert s.manual_w == {"water_heater": 1500}


def test_load_pct_scales_important_devices(home):
    s = session_at(home, 20)
    normal = s.observe().important_load_w
    s._obs = None
    s.controls = Controls(load_pct=150)
    assert s.observe().important_load_w == pytest.approx(normal * 1.5)


# ---------------------------------------------------------------- environment and breakers
def test_grid_can_be_forced_on_or_cut(home):
    s, obs = find_step(home, lambda o: not o.grid_available)
    s._obs = None
    s.controls = Controls(grid="on")
    assert s.observe().grid_available
    s._obs = None
    s.controls = Controls(grid="on", grid_breaker=False)
    assert not s.observe().grid_available
    s, obs = find_step(home, lambda o: o.grid_available)
    s._obs = None
    s.controls = Controls(grid="off")
    assert not s.observe().grid_available


def test_sun_strength_and_panel_breaker(home):
    s, obs = find_step(home, lambda o: o.solar_w > 500)
    full = obs.solar_w
    s._obs = None
    s.controls = Controls(sun_pct=50)
    assert s.observe().solar_w == pytest.approx(full / 2)
    s._obs = None
    s.controls = Controls(pv_breaker=False)
    assert s.observe().solar_w == 0.0
    row = s.step(Decision())
    assert row["solar_w"] == 0.0 and row["solar_to_battery_w"] == 0.0


def test_battery_breaker_disconnects_the_battery(home):
    s = session_at(home, 0, Controls(battery_breaker=False))
    soc = s.battery.soc
    brain = NormalHomeController()
    for _ in range(96):
        row = s.step(brain.decide(s.observe()))
        assert row["battery_to_home_w"] == 0 and row["solar_to_battery_w"] == 0 and row["grid_to_battery_w"] == 0
    assert s.battery.soc == soc
    assert s.battery.max_charge_w == home.battery.max_charge_w  # limits come back after each step


def test_set_battery_level_applies_once(home):
    s = session_at(home, 0, Controls(set_soc=0.9, set_soc_id=1))
    assert s.observe().battery_soc == 0.9
    brain = NormalHomeController()
    s.step(brain.decide(s._obs))
    for _ in range(8):
        s.step(brain.decide(s.observe()))
    assert s.battery.soc != 0.9  # not put back every step
    s.controls = Controls(set_soc=0.2, set_soc_id=2)
    assert s.observe().battery_soc == 0.2


def test_bad_controls_are_refused():
    with pytest.raises(ValueError):
        Controls(grid="maybe")
    with pytest.raises(ValueError):
        Controls(sun_pct=500)
    with pytest.raises(ValueError):
        DeviceSwitch("sometimes")
    assert Controls.from_dict({"brain": {"grid_charge": "force"}}) == Controls()  # brain part is the backend's


# ---------------------------------------------------------------- sensors
def test_battery_voltage_follows_charge_and_current():
    li = circuit_settings({"battery_chemistry": "lifepo4", "battery_nominal_v": 51.2})
    assert 44 < battery_voltage(0.0, 0, li) < battery_voltage(0.5, 0, li) < battery_voltage(1.0, 0, li) < 56
    assert battery_voltage(0.5, 50, li) > battery_voltage(0.5, 0, li) > battery_voltage(0.5, -50, li)
    sla = circuit_settings({"battery_chemistry": "lead_acid", "battery_nominal_v": 12})
    assert 11.7 < battery_voltage(0.5, 0, sla) < 12.6 < battery_voltage(1.0, 0, sla) < 12.9


def test_sensor_readings_match_the_powers(home):
    s, obs = find_step(home, lambda o: o.solar_w > 800)
    row = s.step(NormalHomeController().decide(obs))
    r = read_sensors(row, {"grid_v": 230, "ac_v": 230}, home.battery.capacity_wh)
    batt_w = row["solar_to_battery_w"] + row["grid_to_battery_w"] - row["battery_to_home_w"]
    assert r["battery_v"] * r["battery_a"] == pytest.approx(batt_w)
    assert r["pv_v"] * r["pv_a"] == pytest.approx(row["solar_to_home_w"] + row["solar_to_battery_w"])
    assert r["grid_a"] == pytest.approx(row["grid_w"] / 230 if row["grid_available"] else 0)
    assert r["lux"] == pytest.approx(row["irradiance_wm2"] * 110)


# ---------------------------------------------------------------- start settings
def test_start_settings_change_the_home(scenario_dict):
    data = apply_settings(scenario_dict, {"battery_start_pct": 30, "pv_w": 6000, "grid_on_hours": 4})
    sc = scenario_from_dict(data)
    assert (sc.battery.initial_soc, sc.pv.rated_w, sc.grid_pattern.on_hours) == (0.3, 6000, 4)
    assert scenario_dict["battery"]["initial_soc"] == 0.5  # the original is not changed
    with pytest.raises(ValueError):
        apply_settings(scenario_dict, {"flux_capacitor": 1})
    with pytest.raises(ValueError):  # below the battery's floor
        scenario_from_dict(apply_settings(scenario_dict, {"battery_start_pct": 5}))


# ---------------------------------------------------------------- backend
def test_controls_reach_the_device_and_are_logged(client):
    r = client.post("/api/sim/controls", json={"devices": {"fridge": {"mode": "off"}}, "grid": "off", "sun_pct": 40})
    assert r.status_code == 200
    controls = client.get("/api/device/sim-1/sim").json()["controls"]
    assert controls["devices"]["fridge"]["mode"] == "off"
    assert (controls["grid"], controls["sun_pct"]) == ("off", 40)
    entry = client.get("/api/state").json()["decisions"][-1]
    assert entry["manual"] and "fridge switched OFF" in entry["reason"]
    client.post("/api/sim/controls", json={"devices": {"fridge": {"mode": "auto"}}})
    assert "fridge" not in client.get("/api/device/sim-1/sim").json()["controls"]["devices"]
    client.post("/api/sim/controls", json={"reset": True})
    assert client.get("/api/device/sim-1/sim").json()["controls"]["grid"] == "auto"
    assert client.post("/api/sim/controls", json={"sun_pct": 900}).status_code == 422


def test_unknown_device_is_refused_once_the_home_is_known(client, home):
    client.post("/api/device/sim-1/hello", json={"kind": "simulator", "scenario": "damascus_home"})
    assert client.post("/api/sim/controls", json={"devices": {"jacuzzi": {"mode": "on"}}}).status_code == 400


def test_brain_overrides(client, home):
    dev = hub.device("sim-1")
    s, obs = find_step(home, lambda o: o.grid_available and o.battery_soc < 0.95)
    client.post("/api/sim/controls", json={"brain_grid_charge": "never", "brain_home_supply": "battery"})
    d = dev.decide(obs)
    assert d.grid_charge_w == 0 and d.use_grid_for_loads is False and "Your override" in d.reason
    client.post("/api/sim/controls", json={"brain_grid_charge": "force", "brain_grid_charge_w": 1000,
                                           "brain_home_supply": "auto"})
    d = dev.decide(obs)
    assert d.grid_charge_w == 1000 and d.use_grid_for_loads is True


def test_live_run_obeys_a_switch(client, home):
    client.post("/api/sim/controls", json={"devices": {"fridge": {"mode": "off"}}})
    run_live(client, home, speed=None, sleep=lambda _: None)
    frames = client.get("/api/state").json()["history"]
    assert all(f["devices"]["fridge"] == 0 for f in frames)
    assert all("battery_v" in f["sensors"] for f in frames)


def test_step_once_while_paused(client, home):
    assert client.post("/api/sim/step").status_code == 409  # not paused
    dev = hub.device("sim-1")
    dev.paused = True
    original = client.get
    polls = {"n": 0}

    def get(url, **kw):
        if url.endswith("/sim"):
            polls["n"] += 1
            if polls["n"] <= 3:
                client.post("/api/sim/step")  # the person presses "one step"
            else:
                dev.stop = True
        return original(url, **kw)

    client.get = get
    assert run_live(client, home, speed=None, sleep=lambda _: None) is None
    assert dev.step == 3


def test_start_refuses_bad_settings(client):
    r = client.post("/api/sim/start", json={"settings": {"battery_start_pct": 1}})
    assert r.status_code == 400 and "Bad setting" in r.json()["detail"]
    assert client.post("/api/sim/start", json={"settings": {"nonsense": 1}}).status_code == 400


def test_a_slow_run_still_sees_stop_while_waiting(client, home):
    """At 1x a step waits 15 real minutes; the device must keep asking the backend, so Stop works at once."""
    dev = hub.device("sim-1")
    dev.speed = 1.0
    original = client.get

    def get(url, **kw):
        if url.endswith("/sim"):
            dev.stop = True  # Stop pressed during the wait
        return original(url, **kw)

    client.get = get
    assert run_live(client, home, sleep=lambda _: None) is None
    assert dev.step == 1
