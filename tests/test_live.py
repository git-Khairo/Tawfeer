"""Live mode: the simulated home talks to the backend like the ESP32 will, and the numbers stay exact."""

import warnings

import pandas as pd
import pytest

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    from fastapi.testclient import TestClient

from backend.main import app, hub
from core.controllers import NormalHomeController
from core.types import Decision
from core.wire import decision_to_dict, observation_from_dict, observation_to_dict
from simulator.config import scenario_from_dict
from simulator.environment import Simulator
from simulator.live import run_live


@pytest.fixture
def client():
    hub.devices.clear()
    hub.watchers.clear()
    with TestClient(app) as c:
        yield c
    hub.devices.clear()


@pytest.fixture
def home(scenario_dict):
    return scenario_from_dict(scenario_dict, days=2)


def no_sleep(_):
    pass


def test_step_by_step_session_matches_run(home):
    batch = Simulator(home, NormalHomeController()).run()
    session = Simulator(home, NormalHomeController()).session()
    brain = NormalHomeController()
    while not session.done:
        session.step(brain.decide(session.observe()))
    pd.testing.assert_frame_equal(session.result().log, batch.log, check_exact=True)


def test_step_needs_observe_first(home):
    session = Simulator(home, NormalHomeController()).session()
    with pytest.raises(RuntimeError):
        session.step(Decision())


def test_observation_survives_the_wire(home):
    session = Simulator(home, NormalHomeController()).session()
    for _ in range(80):  # far enough for flexible jobs to appear
        obs = session.observe()
        assert observation_from_dict(observation_to_dict(obs)) == obs
        session.step(NormalHomeController().decide(obs))


def test_live_run_through_backend_matches_batch_run(client, home):
    """The headline check: a live run (brain on the backend, JSON over HTTP) gives exactly the batch numbers."""
    live = run_live(client, home, speed=None, sleep=no_sleep)
    batch = Simulator(home, NormalHomeController()).run().summary
    for key, value in batch.items():
        if isinstance(value, float) and pd.isna(value):
            assert pd.isna(live[key])
        else:
            assert live[key] == value, key

    state = client.get("/api/state").json()
    assert state["run"]["status"] == "finished"
    assert state["run"]["step"] == state["run"]["steps"] == 2 * 96
    assert state["totals"]["grid_kwh"] == pytest.approx(batch["grid_kwh"], abs=1e-3)
    assert state["totals"]["important_served_pct"] == pytest.approx(batch["important_uptime_pct"], abs=1e-3)
    assert len(state["history"]) == 2 * 96
    assert state["decisions"], "the brain's reasons are kept for the dashboard"


def test_backend_runs_the_brain(client, home):
    session = Simulator(home, NormalHomeController()).session()
    client.post("/api/device/sim-1/hello", json={"kind": "simulator", "scenario": "damascus_home",
                                                  "start": home.start.isoformat(), "days": 2})
    obs = session.observe()
    reply = client.post("/api/device/sim-1/observation", json=observation_to_dict(obs)).json()
    assert reply["command"] == decision_to_dict(NormalHomeController().decide(obs))
    assert reply["controller"] == "normal_home"


def test_pause_speed_and_stop_reach_the_device(client, home):
    client.post("/api/sim/control", json={"speed": 900, "paused": True})
    sim = client.get("/api/device/sim-1/sim").json()
    assert (sim["speed"], sim["paused"], sim["stop"]) == (900, True, False)
    client.post("/api/sim/stop", json={})
    sim = client.get("/api/device/sim-1/sim").json()
    assert sim["stop"] is True and sim["paused"] is False


def test_stopped_device_ends_its_run(client, home):
    # hello starts a fresh run (stop cleared), so press Stop right after the first step
    original = client.post

    def post(url, **kw):
        if url.endswith("/readings"):
            hub.device("sim-1").stop = True  # Stop pressed while the first step is being reported
        return original(url, **kw)

    client.post = post
    assert run_live(client, home, speed=None, sleep=no_sleep) is None
    assert hub.device("sim-1").step == 1


def test_dashboard_gets_snapshot_and_frames(client, home):
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "snapshot"
        run_live(client, home, speed=None, sleep=no_sleep)
        kinds = [ws.receive_json()["type"] for _ in range(4)]
        assert kinds[0] == "snapshot"  # sent again by hello
        assert kinds[1:] == ["frame", "frame", "frame"]


def test_bad_messages_are_refused(client):
    assert client.post("/api/device/sim-1/observation", json={"time": "2024-01-01T00:00"}).status_code == 422
    assert client.post("/api/device/sim-1/readings", json={"time": "2024-01-01T00:00"}).status_code == 422


def test_start_checks_its_settings(client):
    assert client.post("/api/sim/start", json={"scenario": "nope"}).status_code == 400
    assert client.post("/api/sim/start", json={"controller": "nope"}).status_code == 400
    r = client.post("/api/sim/start", json={"start": "2030-01-01", "days": 2})
    assert r.status_code == 400 and "Real weather covers" in r.json()["detail"]


def test_options_list_homes_and_brains(client):
    data = client.get("/api/options").json()
    assert {"damascus_home", "model_12v"} <= {s["name"] for s in data["scenarios"]}
    assert "normal_home" in data["controllers"]
    assert data["weather_from"] == "2022-01-01" and data["weather_to"] == "2024-12-31"
