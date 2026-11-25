"""Run the simulator from the command line.

Examples (from the project folder):
    .venv/bin/python -m simulator.run
    .venv/bin/python -m simulator.run --start 2024-07-01 --days 30
    .venv/bin/python -m simulator.run --scenario simulator/scenarios/model_12v.yaml --days 7
    .venv/bin/python -m simulator.run --weather synthetic --sky cloudy --seed 3

Results go to experiments/results/<scenario>__<brain>__<start>__<days>d__seed<seed>/:
    summary.json   the headline numbers
    log.csv        what happened every 15 minutes, and why
    jobs.csv       every flexible device job: when it ran, delay, unmet energy
    days.png       hour-by-hour chart of the first days
    daily.png      where the energy came from, day by day
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from core.controllers import CONTROLLERS, make_controller
from simulator.config import load_scenario
from simulator.environment import REPO_ROOT, SimulationResult, Simulator
from simulator.plots import plot_daily_energy, plot_days

DEFAULT_SCENARIO = REPO_ROOT / "simulator" / "scenarios" / "damascus_home.yaml"


def save(result: SimulationResult, out_root: Path, plots: bool = True) -> Path:
    sc = result.scenario
    folder = out_root / f"{sc.name}__{result.controller}__{sc.start:%Y-%m-%d}__{sc.days}d__seed{sc.seed}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "summary.json").write_text(json.dumps(result.summary, indent=2, ensure_ascii=False), encoding="utf-8")
    result.log.to_csv(folder / "log.csv")
    result.jobs.to_csv(folder / "jobs.csv", index=False)
    if plots:
        label = f"{sc.name} · {result.controller} · from {sc.start:%d %b %Y}"
        plot_days(result.log, folder / "days.png", f"First 3 days — {label}")
        plot_daily_energy(result.log, sc.step_hours, folder / "daily.png", f"Energy per day — {label}")
    return folder


def format_summary(s: dict) -> str:
    cur = s.get("currency", "SYP")
    note = "  (PLACEHOLDER prices - replace with the real price levels)" if s["tariff_is_placeholder"] else ""
    lines = [
        f"Scenario {s['scenario']} | brain: {s['controller']} | {s['start']} + {s['days']} days | weather: {s['weather']}",
        "",
        "MONEY",
        f"  Grid energy used            {s['grid_kwh']:>10,.1f} kWh  ({s['grid_kwh_per_day']:.1f} kWh/day)",
        f"    to run the home           {s['grid_to_home_kwh']:>10,.1f} kWh",
        f"    to charge the battery     {s['grid_for_charging_kwh']:>10,.1f} kWh  (with the charger's loss)",
        f"  Bill for this period        {s['bill_for_period_syp']:>10,.0f} {cur}{note}",
        f"  Bill per 2-month cycle      {s['bill_per_cycle_syp']:>10,.0f} {cur}",
        "",
        "SUN",
        f"  Sun available               {s['solar_available_kwh']:>10,.1f} kWh",
        f"  Sun used                    {s['solar_used_kwh']:>10,.1f} kWh  ({s['solar_utilization_pct']:.0f}%)",
        f"  Sun wasted                  {s['solar_wasted_kwh']:>10,.1f} kWh",
        "",
        "COMFORT",
        f"  Important devices on        {s['important_uptime_pct']:>10.1f} % of the time",
        f"  Flexible jobs done          {s['flexible_jobs_completed']:>6} / {s['flexible_jobs']}",
        f"  Average late start          {s['flexible_avg_late_start_h']:>10.1f} h",
        f"  Average move (early/late)   {s['flexible_avg_moved_h']:>10.1f} h",
        f"  Average late finish         {s['flexible_avg_late_finish_h']:>10.1f} h",
        "",
        "BATTERY & GRID",
        f"  Lowest battery level        {s['battery_min_soc_pct']:>10.0f} %",
        f"  Battery cycles              {s['battery_cycles']:>10.1f}",
        f"  Grid on                     {s['grid_hours_per_day']:>10.1f} h/day",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scenario", type=Path, default=DEFAULT_SCENARIO)
    p.add_argument("--controller", default="normal_home", choices=sorted(CONTROLLERS))
    p.add_argument("--start", help="first day, e.g. 2024-07-01")
    p.add_argument("--days", type=int)
    p.add_argument("--seed", type=int)
    p.add_argument("--weather", dest="weather_source", choices=["csv", "synthetic"])
    p.add_argument("--sky", choices=["sunny", "mixed", "cloudy"], help="for synthetic weather")
    p.add_argument("--out", type=Path, default=REPO_ROOT / "experiments" / "results")
    p.add_argument("--no-plots", action="store_true")
    args = p.parse_args(argv)

    scenario = load_scenario(args.scenario, start=args.start, days=args.days, seed=args.seed,
                             weather_source=args.weather_source, sky=args.sky)
    result = Simulator(scenario, make_controller(args.controller)).run()
    folder = save(result, args.out, plots=not args.no_plots)
    print(format_summary(result.summary))
    print(f"\nSaved to {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
