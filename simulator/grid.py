"""Government electricity: when is the grid on, when is it cut (التقنين)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class RationingPattern:
    """A repeating on/off pattern with randomness.

    Placeholder for Damascus until the team's real grid log replaces it.
    """

    on_hours: float = 2.0  # typical length of an "electricity on" period
    off_hours: float = 4.0  # typical length of a cut
    jitter_hours: float = 0.5  # each period is longer or shorter by up to this much
    skip_probability: float = 0.0  # chance that an expected "on" period does not come at all

    def __post_init__(self) -> None:
        if self.on_hours < 0 or self.off_hours < 0 or self.on_hours + self.off_hours == 0:
            raise ValueError("on_hours and off_hours must be >= 0 and not both zero.")
        if self.jitter_hours < 0 or not 0 <= self.skip_probability <= 1:
            raise ValueError("jitter_hours must be >= 0 and skip_probability in [0, 1].")


def generate_availability(
    index: pd.DatetimeIndex, step_hours: float, pattern: RationingPattern, rng: np.random.Generator
) -> np.ndarray:
    """True/False for every step: is the grid on at the start of this step?"""
    n = len(index)
    if pattern.off_hours == 0:
        return np.ones(n, dtype=bool)
    if pattern.on_hours == 0:
        return np.zeros(n, dtype=bool)

    available = np.zeros(n, dtype=bool)
    total_hours = n * step_hours
    t = -rng.uniform(0.0, pattern.on_hours + pattern.off_hours)  # start somewhere inside a cycle
    is_on = True
    while t < total_hours:
        base = pattern.on_hours if is_on else pattern.off_hours
        duration = max(step_hours, base + rng.uniform(-pattern.jitter_hours, pattern.jitter_hours))
        comes = is_on and rng.random() >= pattern.skip_probability
        if comes:
            # clamp both ends to the run: a period that ends before the start must mark nothing
            first = min(n, max(0, math.ceil(t / step_hours - 1e-9)))
            last = min(n, max(0, math.ceil((t + duration) / step_hours - 1e-9)))
            if last > first:
                available[first:last] = True
        t += duration
        is_on = not is_on
    return available


def load_grid_log(path: str | Path, index: pd.DatetimeIndex) -> np.ndarray:
    """Real grid log: a CSV with one row per "electricity on" period, columns `start,end` (local time).

    Record whole days (from 00:00 of the first day to 24:00 of the last). Gaps between rows inside the
    recorded days are power cuts, but days outside the log are unknown, so they raise an error instead of
    silently becoming "grid off".
    """
    log = pd.read_csv(path, parse_dates=["start", "end"])
    if log.empty:
        raise ValueError(f"Grid log {path} has no rows.")
    step = index[1] - index[0] if len(index) > 1 else pd.Timedelta(minutes=15)
    # recorded days: from 00:00 of the first row's day to 24:00 of the last row's START day
    # (a last period that runs past midnight does not claim the next day as recorded)
    log_start, log_end = log["start"].min().normalize(), log["start"].max().normalize() + pd.Timedelta(days=1)
    if index[0] < log_start or index[-1] + step > log_end:
        raise ValueError(
            f"Grid log {path} covers {log_start:%Y-%m-%d} to {log_end - pd.Timedelta(days=1):%Y-%m-%d}, "
            f"but the simulation needs {index[0]:%Y-%m-%d} to {index[-1]:%Y-%m-%d}. "
            "Run the simulation on the dates of the log (with weather for the same dates)."
        )
    available = np.zeros(len(index), dtype=bool)
    for row in log.itertuples(index=False):
        if row.end <= row.start:
            raise ValueError(f"Grid log row has end before start: {row.start} -> {row.end}")
        available |= (index >= row.start) & (index < row.end)
    return available
