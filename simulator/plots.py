"""Charts in the Tawfeer brand colours."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

TEAL, TEAL_DARK, SUN, SAND = "#0E5A52", "#0A423C", "#F2A516", "#FBF6EC"
GRID_GREY, GRID_ON_BG, WASTE = "#5E6E6C", "#E3EEEC", "#F7D58C"
SUN_LIGHT, GRID_LIGHT = "#F8C966", "#A9BCB8"

plt.rcParams.update({
    "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#B8C6C3", "axes.titleweight": "bold", "axes.titlesize": 12,
})


def plot_days(log: pd.DataFrame, path: Path, title: str, start: pd.Timestamp | None = None, days: int = 3) -> Path:
    """Hour-by-hour view: sun, home use, grid import, grid-on periods and battery level."""
    start = log.index[0] if start is None else start
    part = log.loc[start : start + pd.Timedelta(days=days) - pd.Timedelta(minutes=1)]
    home_kw = (part.important_w + part.flexible_w) / 1000
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(11, 6), sharex=True, height_ratios=[3, 1.3])

    _shade_grid_on(ax, part)
    _shade_grid_on(ax2, part)
    ax.fill_between(part.index, part.solar_w / 1000, color=SUN, alpha=0.35, linewidth=0, label="Sun available")
    ax.plot(part.index, part.solar_w / 1000, color=SUN, linewidth=1.4)
    ax.plot(part.index, home_kw, color=TEAL_DARK, linewidth=1.6, label="Home use")
    ax.plot(part.index, part.grid_w / 1000, color=GRID_GREY, linewidth=1.3, linestyle="--", label="Taken from grid (billed)")
    ax.set_ylabel("Power (kW)")
    ax.set_title(title, loc="left")
    ax.legend(loc="upper left", frameon=False, ncol=4, fontsize=9)
    ax.set_ylim(bottom=0)

    ax2.plot(part.index, part.soc * 100, color=TEAL, linewidth=1.8)
    ax2.set_ylabel("Battery (%)")
    ax2.set_ylim(0, 105)
    ax2.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 6, 12, 18]))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n%H:%M"))
    ax2.text(0.995, 0.04, "shaded = government electricity on", transform=ax2.transAxes,
             ha="right", va="bottom", fontsize=8, color=GRID_GREY)
    return _save(fig, path)


def plot_daily_energy(log: pd.DataFrame, step_hours: float, path: Path, title: str,
                      figsize: tuple[float, float] = (11, 4.2)) -> Path:
    """One bar per day: where the energy came from (sun used, grid), and below zero the sun that was wasted.

    Battery-to-home is not stacked, because that energy already came from the sun or the grid earlier;
    stacking it as well would count it twice.
    """
    kwh = (log[["solar_to_home_w", "solar_to_battery_w", "grid_to_home_w", "grid_w", "solar_wasted_w"]]
           .resample("D").sum() * step_hours / 1000)
    kwh["grid_to_battery_w"] = kwh.grid_w - kwh.grid_to_home_w  # billed energy for charging, with the charger's loss
    fig, ax = plt.subplots(figsize=figsize)
    x = kwh.index
    w = 0.8
    ax.bar(x, kwh.solar_to_home_w, w, color=SUN, label="Sun → home")
    ax.bar(x, kwh.solar_to_battery_w, w, bottom=kwh.solar_to_home_w, color=SUN_LIGHT, label="Sun → battery")
    b2 = kwh.solar_to_home_w + kwh.solar_to_battery_w
    ax.bar(x, kwh.grid_to_home_w, w, bottom=b2, color=GRID_GREY, label="Grid → home (billed)")
    b3 = b2 + kwh.grid_to_home_w
    ax.bar(x, kwh.grid_to_battery_w, w, bottom=b3, color=GRID_LIGHT, label="Grid → battery (billed)")
    ax.bar(x, -kwh.solar_wasted_w, w, color=WASTE, hatch="////", edgecolor="#E0A93A", linewidth=0,
           label="Sun wasted (below zero)")
    ax.axhline(0, color="#B8C6C3", linewidth=0.8)
    ax.set_ylabel("Energy per day (kWh)")
    ax.set_title(title, loc="left")
    ax.legend(loc="upper left", frameon=False, ncol=3, fontsize=9, bbox_to_anchor=(0, -0.12))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    return _save(fig, path)


def _shade_grid_on(ax, part: pd.DataFrame) -> None:
    on = part.grid_available.to_numpy()
    idx = part.index
    step = idx[1] - idx[0] if len(idx) > 1 else pd.Timedelta(minutes=15)
    i = 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]:
                j += 1
            ax.axvspan(idx[i], idx[j - 1] + step, color=GRID_ON_BG, linewidth=0, zorder=0)
            i = j
        else:
            i += 1


def _save(fig, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
    return path
