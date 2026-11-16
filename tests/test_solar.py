import numpy as np
import pandas as pd
import pytest

from simulator.solar import PVSystem, solar_elevation_deg, synthetic_weather

DAMASCUS = dict(lat=33.51, lon=36.29, utc_offset_hours=3)


def test_sun_highest_around_local_noon():
    times = pd.date_range("2024-06-21", periods=24 * 4, freq="15min")
    elev = solar_elevation_deg(times, **DAMASCUS)
    peak = times[int(np.argmax(elev))]
    assert 11.5 <= peak.hour + peak.minute / 60 <= 13.0  # Damascus solar noon is ~12:35 local (UTC+3)
    assert elev.max() == pytest.approx(90 - 33.51 + 23.44, abs=1.0)  # summer solstice noon height


def test_no_sun_at_night():
    index = pd.date_range("2024-01-01", periods=7 * 96, freq="15min")
    w = synthetic_weather(index, 0.25, 33.51, 36.29, 3, "sunny", np.random.default_rng(0))
    night = (index.hour < 5) | (index.hour >= 19)
    assert (w["irradiance_wm2"][night] == 0).all()
    assert w["irradiance_wm2"].max() > 400


def test_cloudy_days_get_less_sun_than_sunny_days():
    index = pd.date_range("2024-03-01", periods=10 * 96, freq="15min")
    sunny = synthetic_weather(index, 0.25, 33.51, 36.29, 3, "sunny", np.random.default_rng(1))
    cloudy = synthetic_weather(index, 0.25, 33.51, 36.29, 3, "cloudy", np.random.default_rng(1))
    assert cloudy["irradiance_wm2"].sum() < 0.6 * sunny["irradiance_wm2"].sum()


def test_pv_power_scales_and_loses_power_when_hot():
    pv = PVSystem(rated_w=1000, derate=1.0)
    assert pv.power_w(0, 25) == 0
    # at standard test conditions the cell is hotter than the air, so slightly below rated
    assert 850 < float(pv.power_w(1000, 25)) < 1000
    assert pv.power_w(1000, 40) < pv.power_w(1000, 10)


def test_unknown_sky_rejected():
    index = pd.date_range("2024-01-01", periods=4, freq="15min")
    with pytest.raises(ValueError):
        synthetic_weather(index, 0.25, 33.51, 36.29, 3, "rainbow", np.random.default_rng(0))
