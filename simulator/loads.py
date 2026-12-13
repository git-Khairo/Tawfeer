"""The home: important devices (always on when needed) and flexible devices (can be moved in time)."""

from __future__ import annotations

import zlib
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ImportantDevice:
    """A device that must stay on whenever it is needed: fridge, lights, router, medical device."""

    name: str
    power_w: float
    windows: tuple[tuple[float, float], ...] = ((0.0, 24.0),)  # hours of the day it is on, e.g. ((18, 24),)

    def __post_init__(self) -> None:
        if self.power_w < 0:
            raise ValueError(f"{self.name}: power cannot be negative.")
        for start, end in self.windows:
            if not 0 <= start < end <= 24:
                raise ValueError(f"{self.name}: each window needs 0 <= start < end <= 24.")


@dataclass(frozen=True)
class FlexibleDevice:
    """A device whose job can be moved in time: water heater, washing machine, water pump."""

    name: str
    power_w: float
    hours_per_run: float  # how long one job takes
    earliest_hour: float  # job may start from this hour of the day
    deadline_hour: float  # job must be finished by this hour (can be > 24 = next day)
    preferred_hour: float  # when the family normally starts it
    every_days: int = 1  # 1 = every day, 2 = every second day, ...
    interruptible: bool = True  # False = once started it runs to the end (e.g. a washing machine programme)

    def __post_init__(self) -> None:
        if self.power_w <= 0 or self.hours_per_run <= 0 or self.every_days < 1:
            raise ValueError(f"{self.name}: power, hours_per_run and every_days must be positive.")
        if not self.earliest_hour <= self.preferred_hour < self.deadline_hour:
            raise ValueError(f"{self.name}: need earliest_hour <= preferred_hour < deadline_hour.")
        if self.deadline_hour - self.preferred_hour < self.hours_per_run:
            raise ValueError(f"{self.name}: not enough time between preferred_hour and deadline_hour.")

    @property
    def energy_wh(self) -> float:
        return self.power_w * self.hours_per_run


@dataclass
class Job:
    """One run of a flexible device, tracked by the simulator."""

    name: str
    device: str
    power_w: float
    energy_wh: float
    earliest: pd.Timestamp
    deadline: pd.Timestamp
    preferred_start: pd.Timestamp
    interruptible: bool = True
    done_wh: float = 0.0
    first_run: pd.Timestamp | None = None
    finished: pd.Timestamp | None = None

    @property
    def remaining_wh(self) -> float:
        return max(0.0, self.energy_wh - self.done_wh)

    @property
    def must_continue(self) -> bool:
        """A job that cannot be paused has started and is not finished yet."""
        return not self.interruptible and self.first_run is not None and self.remaining_wh > 1e-6


def important_load_by_device(
    devices: tuple[ImportantDevice, ...],
    index: pd.DatetimeIndex,
    seed: int,
    daily_variation: float = 0.10,
) -> dict[str, np.ndarray]:
    """Power needed by each important device at every step (W), with a little day-to-day variation.

    Each device has its own random numbers (from the seed and its name), so adding a device or making
    the run longer does not change the other devices or the earlier days.
    """
    hour = (index.hour + index.minute / 60.0).to_numpy()
    day_codes, days = pd.factorize(index.normalize())
    out: dict[str, np.ndarray] = {}
    for dev in devices:
        on = np.zeros(len(index), dtype=bool)
        for start, end in dev.windows:
            on |= (hour >= start) & (hour < end)
        rng = np.random.default_rng([seed, zlib.crc32(dev.name.encode("utf-8"))])
        factor = rng.uniform(1 - daily_variation, 1 + daily_variation, len(days))[day_codes]
        out[dev.name] = dev.power_w * on * factor
    return out


def important_load_w(
    devices: tuple[ImportantDevice, ...],
    index: pd.DatetimeIndex,
    seed: int,
    daily_variation: float = 0.10,
) -> np.ndarray:
    """Total power needed by the important devices at every step (W)."""
    total = np.zeros(len(index))
    for arr in important_load_by_device(devices, index, seed, daily_variation).values():
        total += arr
    return total


def make_jobs(devices: tuple[FlexibleDevice, ...], start: pd.Timestamp, days: int) -> list[Job]:
    """All flexible jobs whose deadline falls inside the simulated period."""
    end = start + pd.Timedelta(days=days)
    jobs: list[Job] = []
    for day in range(days):
        day_start = start.normalize() + pd.Timedelta(days=day)
        for dev in devices:
            if day % dev.every_days:
                continue
            deadline = day_start + pd.Timedelta(hours=dev.deadline_hour)
            if deadline > end:
                continue
            jobs.append(
                Job(
                    name=f"{dev.name}@{day_start:%Y-%m-%d}",
                    device=dev.name,
                    power_w=dev.power_w,
                    energy_wh=dev.energy_wh,
                    earliest=day_start + pd.Timedelta(hours=dev.earliest_hour),
                    deadline=deadline,
                    preferred_start=day_start + pd.Timedelta(hours=dev.preferred_hour),
                    interruptible=dev.interruptible,
                )
            )
    return jobs
