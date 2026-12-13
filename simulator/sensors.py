"""Simulated sensors: what the ESP32 would read in this step (volts, amps, light, temperature).

The energy model works in watts. The real hardware reads volts and amps, so live mode turns each step's
powers into the readings the sensors would give. Then the dashboard can show the same numbers the real
prototype will show, and later the two can be compared side by side.

Simple on purpose: the battery voltage follows its charge (an open-circuit voltage curve for its chemistry)
plus the drop or rise across its internal resistance. The settings come from the scenario's `circuit:` part.
"""

from __future__ import annotations

import numpy as np

# open-circuit voltage of ONE cell against state of charge
OCV = {
    "lifepo4": ([0.0, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 0.9, 0.97, 1.0],
                [2.80, 3.05, 3.20, 3.25, 3.28, 3.30, 3.33, 3.35, 3.40, 3.45]),
    "lead_acid": ([0.0, 0.25, 0.5, 0.75, 1.0], [1.97, 2.02, 2.06, 2.10, 2.13]),
}
CELL_V = {"lifepo4": 3.2, "lead_acid": 2.0}
LUX_PER_WM2 = 110.0  # daylight: about 110 lux per W/m² of sunlight
BH1750_MAX_LUX = 120_000.0  # with MTreg = 31 the BH1750 reads up to about 120 klux

DEFAULTS = {
    "battery_chemistry": "lifepo4",
    "battery_nominal_v": 51.2,
    "battery_resistance_ohm": 0.03,
    "pv_vmp_v": 334.0,
    "pv_voc_v": 400.0,
    "grid_v": 230.0,
    "ac_v": 230.0,
    "kind": "hybrid_inverter",
}


def circuit_settings(circuit: dict | None) -> dict:
    out = {**DEFAULTS, **{k: v for k, v in (circuit or {}).items() if k in DEFAULTS}}
    if out["battery_chemistry"] not in OCV:
        raise ValueError(f"circuit.battery_chemistry must be one of {sorted(OCV)}.")
    return out


def battery_voltage(soc: float, current_a: float, c: dict) -> float:
    """Terminal voltage: open-circuit voltage for this charge, plus I·R (current > 0 = charging)."""
    chem = c["battery_chemistry"]
    cells = c["battery_nominal_v"] / CELL_V[chem]
    xs, ys = OCV[chem]
    return float(cells * np.interp(soc, xs, ys) + current_a * c["battery_resistance_ohm"])


def read_sensors(row: dict, circuit: dict | None, capacity_wh: float, battery_temp_c: float | None = None,
                 step_hours: float = 0.25) -> dict:
    """The sensor readings for one log row (see HomeSession.step). battery_temp_c = last step's value."""
    c = circuit_settings(circuit)
    batt_w = row["solar_to_battery_w"] + row["grid_to_battery_w"] - row["battery_to_home_w"]  # >0 charging
    nominal = c["battery_nominal_v"]
    current = batt_w / nominal
    for _ in range(3):  # the current depends on the voltage and the voltage on the current
        volts = battery_voltage(row["soc"], current, c)
        current = batt_w / volts
    volts = battery_voltage(row["soc"], current, c)

    pv_used = row["solar_to_home_w"] + row["solar_to_battery_w"]
    sun = row["solar_w"] > 0.5
    if not sun:
        pv_v = 0.0
    elif c["kind"] == "dc_12v":  # PWM: the panel is pulled to the battery voltage while it charges
        pv_v = volts + 0.3 if pv_used > 0.05 else c["pv_voc_v"]
    else:  # MPPT holds the panels at their best voltage; with nothing drawn they float at open circuit
        pv_v = c["pv_vmp_v"] if pv_used > 0.5 else c["pv_voc_v"]
    pv_a = pv_used / pv_v if pv_v > 0 else 0.0

    grid_v = c["grid_v"] if row["grid_available"] else 0.0
    grid_a = row["grid_w"] / grid_v if grid_v else 0.0
    home_w = row["solar_to_home_w"] + row["battery_to_home_w"] + row["grid_to_home_w"]
    load_v = c["ac_v"] if c["ac_v"] else volts  # 12V model: the loads sit on the battery bus
    load_a = home_w / load_v if load_v else 0.0

    # battery temperature: follows the air (indoors, a little warmer) and warms with heavy current
    c_rate = abs(batt_w) / capacity_wh  # 0.5 = half the capacity per hour
    target = row["temp_c"] + 2.0 + 8.0 * min(1.0, c_rate / 0.5)
    previous = target if battery_temp_c is None else battery_temp_c
    batt_temp = previous + (target - previous) * min(1.0, step_hours / 1.5)  # ~1.5 h to settle

    return {
        "pv_v": pv_v,
        "pv_a": pv_a,
        "battery_v": volts,
        "battery_a": current,
        "battery_temp_c": batt_temp,
        "grid_v": grid_v,
        "grid_a": grid_a,
        "load_v": load_v,
        "load_a": load_a,
        "lux": min(BH1750_MAX_LUX, max(0.0, row["irradiance_wm2"]) * LUX_PER_WM2),
        "air_temp_c": row["temp_c"],
    }
