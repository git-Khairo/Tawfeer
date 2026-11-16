"""Electricity bill with price levels (tiers) per billing cycle."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Tier:
    up_to_kwh: float | None  # upper limit of this level within one cycle; None = no limit
    price_per_kwh: float


@dataclass(frozen=True)
class Tariff:
    tiers: tuple[Tier, ...]
    cycle_days: int = 60  # Syrian bills come every 2 months
    currency: str = "SYP"
    placeholder: bool = True  # True until the real price levels are entered

    def __post_init__(self) -> None:
        if not self.tiers:
            raise ValueError("A tariff needs at least one tier.")
        if self.tiers[-1].up_to_kwh is not None:
            raise ValueError("The last tier must have no upper limit (up_to_kwh: null).")
        limits = [t.up_to_kwh for t in self.tiers[:-1]]
        if any(lim is None for lim in limits) or limits != sorted(limits) or any(lim <= 0 for lim in limits):
            raise ValueError("Tier limits must be positive and increasing.")
        if any(t.price_per_kwh < 0 for t in self.tiers):
            raise ValueError("Prices cannot be negative.")

    def cost(self, kwh: float, days: float | None = None) -> float:
        """Bill for `kwh` of grid energy used over `days` (default: one full cycle).

        Tier sizes are scaled to the period, so 30 days get half of each 60-day tier.
        """
        if kwh < 0:
            raise ValueError("Energy cannot be negative.")
        scale = 1.0 if days is None else days / self.cycle_days
        total, lower, remaining = 0.0, 0.0, kwh
        for tier in self.tiers:
            upper = math.inf if tier.up_to_kwh is None else tier.up_to_kwh * scale
            amount = min(remaining, upper - lower)
            total += amount * tier.price_per_kwh
            remaining -= amount
            lower = upper
            if remaining <= 0:
                break
        return total

    @classmethod
    def from_dict(cls, data: dict) -> "Tariff":
        tiers = tuple(Tier(t.get("up_to_kwh"), float(t["price_per_kwh"])) for t in data["tiers"])
        return cls(
            tiers=tiers,
            cycle_days=int(data.get("cycle_days", 60)),
            currency=data.get("currency", "SYP"),
            placeholder=bool(data.get("placeholder", True)),
        )
