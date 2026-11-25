"""Sun model: how much power the solar panels make every step.

Two sources of sunlight:
- real weather: an hourly CSV for Damascus (see scripts/download_weather.py)
- synthetic: a clear-sky model plus random clouds (works offline; used by the tests)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

SKY_TYPES = {
    # range of the daily "clearness" (1 = perfectly clear sky)
    "sunny": (0.85, 1.00),
    "mixed": (0.45, 1.00),
    "cloudy": (0.15, 0.50),
}


@dataclass(frozen=True)
class PVSystem:
    """Solar panels: rated power plus simple real-world losses."""

    rated_w: float  # nameplate power, e.g. 4400 for 8 x 550 W panels
    derate: float = 0.80  # wiring, dust, inverter and mismatch losses (0.75 for a small PWM system)
    temp_coeff_per_c: float = -0.004  # panels lose ~0.4% power per °C above 25 °C cell temperature
    noct_c: float = 45.0  # nominal operating cell temperature

    def power_w(self, irradiance_wm2, air_temp_c) -> np.ndarray:
        irr = np.clip(np.asarray(irradiance_wm2, dtype=float), 0.0, None)
        cell_c = np.asarray(air_temp_c, dtype=float) + (self.noct_c - 20.0) / 800.0 * irr
        temp_factor = 1.0 + self.temp_coeff_per_c * (cell_c - 25.0)
        return np.clip(self.rated_w * irr / 1000.0 * self.derate * temp_factor, 0.0, None)


def solar_elevation_deg(times: pd.DatetimeIndex, lat: float, lon: float, utc_offset_hours: float) -> np.ndarray:
    """Sun height above the horizon (degrees) for local times. NOAA simplified formulas."""
    doy = times.day_of_year.to_numpy()
    hour = (times.hour + times.minute / 60.0 + times.second / 3600.0).to_numpy()
    gamma = 2 * np.pi / 365.0 * (doy - 1 + (hour - 12) / 24.0)
    eqtime = 229.18 * (
        0.000075 + 0.001868 * np.cos(gamma) - 0.032077 * np.sin(gamma)
        - 0.014615 * np.cos(2 * gamma) - 0.040849 * np.sin(2 * gamma)
    )
    decl = (
        0.006918 - 0.399912 * np.cos(gamma) + 0.070257 * np.sin(gamma)
        - 0.006758 * np.cos(2 * gamma) + 0.000907 * np.sin(2 * gamma)
        - 0.002697 * np.cos(3 * gamma) + 0.00148 * np.sin(3 * gamma)
    )
    true_solar_min = hour * 60.0 + eqtime + 4.0 * lon - 60.0 * utc_offset_hours
    hour_angle = np.radians(true_solar_min / 4.0 - 180.0)
    lat_r = np.radians(lat)
    cos_zenith = np.sin(lat_r) * np.sin(decl) + np.cos(lat_r) * np.cos(decl) * np.cos(hour_angle)
    return 90.0 - np.degrees(np.arccos(np.clip(cos_zenith, -1.0, 1.0)))


def clear_sky_irradiance(elevation_deg: np.ndarray) -> np.ndarray:
    """Clear-sky sunlight on flat ground (W/m²), Haurwitz model."""
    cos_z = np.sin(np.radians(np.clip(elevation_deg, 0.0, 90.0)))
    with np.errstate(divide="ignore", invalid="ignore"):
        ghi = 1098.0 * cos_z * np.exp(-0.057 / np.where(cos_z > 0, cos_z, 1.0))
    return np.where(cos_z > 0.01, ghi, 0.0)


def synthetic_weather(
    index: pd.DatetimeIndex,
    step_hours: float,
    lat: float,
    lon: float,
    utc_offset_hours: float,
    sky: str,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Made-up but realistic weather: clear-sky sun, random clouds per day, Damascus-like temperatures."""
    if sky not in SKY_TYPES:
        raise ValueError(f"Unknown sky type '{sky}'. Use one of: {', '.join(SKY_TYPES)}")
    mid = index + pd.Timedelta(hours=step_hours / 2)  # sun position in the middle of each step
    ghi_clear = clear_sky_irradiance(solar_elevation_deg(mid, lat, lon, utc_offset_hours))

    day_codes, days = pd.factorize(index.normalize())
    low, high = SKY_TYPES[sky]
    daily_clearness = rng.uniform(low, high, len(days))[day_codes]
    # passing clouds inside the day (smoothed noise), stronger on mixed/cloudy days
    wobble = np.convolve(rng.normal(0.0, 1.0, len(index)), np.ones(4) / 4, mode="same")
    strength = 0.03 if sky == "sunny" else 0.15
    clearness = np.clip(daily_clearness + strength * wobble, 0.05, 1.0)

    doy = mid.day_of_year.to_numpy()
    hour = (mid.hour + mid.minute / 60.0).to_numpy()
    # Damascus: ~7 °C mean in January, ~27 °C in July; warmest around 15:00
    temp_c = 17.0 - 10.0 * np.cos(2 * np.pi * (doy - 15) / 365.0) + 6.0 * np.sin(2 * np.pi * (hour - 9) / 24.0)

    return pd.DataFrame({"irradiance_wm2": ghi_clear * clearness, "temp_c": temp_c}, index=index)


def load_weather_csv(path: str | Path, index: pd.DatetimeIndex, step_hours: float) -> pd.DataFrame:
    """Real hourly weather (local time) resampled to the simulation steps.

    Uses tilted-panel sunlight (gti_wm2) when the file has it, else flat-ground sunlight (ghi_wm2).
    Sunlight values are averages over the hour *before* each timestamp, so they are centred first;
    temperature is the value *at* the timestamp, so it is not shifted (Open-Meteo conventions).
    The file covers the hour before its first row up to its last row.
    """
    df = pd.read_csv(path, parse_dates=["time"]).set_index("time").sort_index()
    sun_col = "gti_wm2" if "gti_wm2" in df.columns and df["gti_wm2"].notna().any() else "ghi_wm2"
    first_row, last_row = df.index[0], df.index[-1]
    if index[0] < first_row - pd.Timedelta(hours=1) or index[-1] + pd.Timedelta(hours=step_hours) > last_row:
        raise ValueError(
            f"Weather file {path} covers {first_row - pd.Timedelta(hours=1):%Y-%m-%d %H:%M} to "
            f"{last_row:%Y-%m-%d %H:%M}, but the simulation needs {index[0]:%Y-%m-%d %H:%M} to "
            f"{index[-1] + pd.Timedelta(hours=step_hours):%Y-%m-%d %H:%M}."
        )

    mid = index + pd.Timedelta(hours=step_hours / 2)

    def at_mid(series: pd.Series) -> np.ndarray:
        both = series.reindex(series.index.union(mid)).interpolate(method="time", limit_direction="both")
        return both.reindex(mid).to_numpy()

    sun = df[sun_col].copy()
    sun.index = sun.index - pd.Timedelta(minutes=30)
    merged = pd.DataFrame({"irradiance_wm2": at_mid(sun), "temp_c": at_mid(df["temp_c"])}, index=index)
    merged["irradiance_wm2"] = merged["irradiance_wm2"].clip(lower=0).fillna(0.0)
    return merged
