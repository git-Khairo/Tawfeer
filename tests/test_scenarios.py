"""The scenario files in the repo load and run, with real and synthetic weather."""

from pathlib import Path

import pytest

from core.controllers import NormalHomeController
from simulator.config import load_scenario, scenario_from_dict
from simulator.environment import REPO_ROOT, Simulator

SCENARIOS = sorted((REPO_ROOT / "simulator" / "scenarios").glob("*.yaml"))


@pytest.mark.parametrize("path", SCENARIOS, ids=lambda p: p.stem)
@pytest.mark.parametrize("source", ["csv", "synthetic"])
def test_scenario_files_run(path: Path, source: str):
    sc = load_scenario(path, days=3, weather_source=source)
    res = Simulator(sc, NormalHomeController()).run()
    assert len(res.log) == 3 * 96
    assert res.summary["solar_available_kwh"] > 0


def test_real_weather_gives_more_sun_in_june_than_january():
    path = REPO_ROOT / "simulator" / "scenarios" / "damascus_home.yaml"
    jan = Simulator(load_scenario(path, start="2024-01-01", days=14), NormalHomeController()).run()
    jun = Simulator(load_scenario(path, start="2024-06-01", days=14), NormalHomeController()).run()
    assert jun.summary["solar_available_kwh"] > 1.3 * jan.summary["solar_available_kwh"]


def test_weather_file_must_cover_the_period():
    path = REPO_ROOT / "simulator" / "scenarios" / "damascus_home.yaml"
    sc = load_scenario(path, start="2030-01-01", days=2)
    with pytest.raises(ValueError, match="covers"):
        Simulator(sc, NormalHomeController()).run()


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["period"].update(step_minutes=7),
        lambda d: d["weather"].update(source="moon"),
        lambda d: d["grid"].update(pattern=None, log=None),
        lambda d: d["flexible_devices"].append(dict(d["flexible_devices"][0])),  # duplicate name
        lambda d: d["battery"].update(initial_soc=0.05),
    ],
)
def test_bad_scenarios_are_rejected(scenario_dict, change):
    change(scenario_dict)
    with pytest.raises(ValueError):
        scenario_from_dict(scenario_dict)


def test_weather_file_must_cover_the_start():
    path = REPO_ROOT / "simulator" / "scenarios" / "damascus_home.yaml"
    sc = load_scenario(path, start="2021-12-30", days=3)
    with pytest.raises(ValueError, match="covers"):
        Simulator(sc, NormalHomeController()).run()


def test_temperature_is_not_shifted_but_sunlight_is():
    import pandas as pd

    from simulator.solar import load_weather_csv

    path = REPO_ROOT / "data" / "weather" / "damascus_2022_2024.csv"
    raw = pd.read_csv(path, parse_dates=["time"]).set_index("time")
    index = pd.date_range("2024-07-01", periods=96, freq="15min")
    w = load_weather_csv(path, index, 0.25)
    t0, t1 = raw.loc["2024-07-01 00:00", "temp_c"], raw.loc["2024-07-01 01:00", "temp_c"]
    assert w.temp_c.iloc[0] == pytest.approx(t0 + (t1 - t0) * 7.5 / 60)  # 00:07:30, between 00:00 and 01:00
    g7, g8 = raw.loc["2024-07-01 08:00", "gti_wm2"], raw.loc["2024-07-01 09:00", "gti_wm2"]
    # the 08:00-08:15 step sits between the hour means centred at 07:30 and 08:30
    assert w.irradiance_wm2.iloc[32] == pytest.approx(g7 + (g8 - g7) * 37.5 / 60)
