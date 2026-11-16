"""Battery model: a tank of energy with limits and losses."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Battery:
    capacity_wh: float  # usable nameplate energy, e.g. 10_000 for a 10 kWh battery
    soc: float  # state of charge, 0..1
    min_soc: float  # never go below this (protects battery life)
    max_soc: float  # never go above this
    max_charge_w: float  # charging power limit (into the battery)
    max_discharge_w: float  # discharging power limit (out of the battery)
    charge_efficiency: float = 0.95  # share of charging energy that is stored
    discharge_efficiency: float = 0.95  # share of stored energy that comes out as useful energy

    def __post_init__(self) -> None:
        if self.capacity_wh <= 0:
            raise ValueError("Battery capacity must be positive.")
        if not 0 <= self.min_soc < self.max_soc <= 1:
            raise ValueError("Need 0 <= min_soc < max_soc <= 1.")
        if not self.min_soc <= self.soc <= self.max_soc:
            raise ValueError("Initial soc must be between min_soc and max_soc.")
        for eff in (self.charge_efficiency, self.discharge_efficiency):
            if not 0 < eff <= 1:
                raise ValueError("Efficiencies must be in (0, 1].")
        if self.max_charge_w < 0 or self.max_discharge_w < 0:
            raise ValueError("Power limits cannot be negative.")

    @property
    def energy_wh(self) -> float:
        return self.soc * self.capacity_wh

    def charge(self, power_w: float, hours: float) -> float:
        """Offer `power_w` to the battery for `hours`. Returns the power it actually took (W)."""
        if power_w <= 0 or hours <= 0:
            return 0.0
        room_wh = max(0.0, (self.max_soc - self.soc) * self.capacity_wh)
        accepted = min(power_w, self.max_charge_w, room_wh / (hours * self.charge_efficiency))
        self.soc = min(self.max_soc, self.soc + accepted * hours * self.charge_efficiency / self.capacity_wh)
        return accepted

    def discharge(self, power_w: float, hours: float) -> float:
        """Ask the battery for `power_w` for `hours`. Returns the power it actually delivered (W)."""
        if power_w <= 0 or hours <= 0:
            return 0.0
        available_wh = max(0.0, (self.soc - self.min_soc) * self.capacity_wh)
        delivered = min(power_w, self.max_discharge_w, available_wh * self.discharge_efficiency / hours)
        self.soc = max(self.min_soc, self.soc - delivered * hours / self.discharge_efficiency / self.capacity_wh)
        return delivered
