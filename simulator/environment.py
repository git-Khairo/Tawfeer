"""The engine: a clock that ticks every step (15 minutes) and moves energy around the home.

Order of energy flow in every step:
1. The sun feeds the home (important devices first, then flexible devices).
2. What is still missing comes from the grid (if it is on and the brain says so) or from the battery.
   If the battery runs out and the grid is on, the grid tops up.
3. Extra sun charges the battery; whatever the battery cannot take is wasted.
4. If the grid is on and the brain asks for it, the battery charges from the grid (inverter charger limit).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from core.controllers.base import Controller
from core.types import Decision, FlexibleJob, Observation
from simulator.config import Scenario
from simulator.grid import generate_availability, load_grid_log
from simulator.loads import Job, important_load_w, make_jobs
from simulator.metrics import summarize
from simulator.solar import load_weather_csv, synthetic_weather

REPO_ROOT = Path(__file__).resolve().parent.parent
EPS = 1e-9


@dataclass
class SimulationResult:
    scenario: Scenario
    controller: str
    log: pd.DataFrame  # one row per step: what happened and why
    jobs: pd.DataFrame  # one row per flexible job: when it ran, delay, unmet energy
    summary: dict  # the headline numbers (bill, grid kWh, wasted sun, ...)


class Simulator:
    def __init__(self, scenario: Scenario, controller: Controller, root: Path = REPO_ROOT):
        self.scenario = scenario
        self.controller = controller
        self.root = Path(root)

    # ---------------------------------------------------------------- inputs
    def build_inputs(self) -> pd.DataFrame:
        """Sun, important load and grid availability for every step. Same seed -> same inputs."""
        sc = self.scenario
        index = pd.date_range(sc.start, periods=int(sc.days * 24 * 60 / sc.step_minutes), freq=f"{sc.step_minutes}min")
        weather_rng, load_rng, grid_rng = (np.random.default_rng(s) for s in np.random.SeedSequence(sc.seed).spawn(3))

        if sc.weather_source == "csv":
            weather = load_weather_csv(self.root / sc.weather_path, index, sc.step_hours)
        else:
            weather = synthetic_weather(
                index, sc.step_hours, sc.latitude, sc.longitude, sc.utc_offset_hours, sc.sky, weather_rng
            )

        if sc.grid_log:
            grid = load_grid_log(self.root / sc.grid_log, index)
        else:
            grid = generate_availability(index, sc.step_hours, sc.grid_pattern, grid_rng)

        return pd.DataFrame(
            {
                "irradiance_wm2": weather["irradiance_wm2"].to_numpy(),
                "temp_c": weather["temp_c"].to_numpy(),
                "solar_w": sc.pv.power_w(weather["irradiance_wm2"], weather["temp_c"]),
                "important_w": important_load_w(sc.important_devices, index, load_rng),
                "grid_available": grid,
            },
            index=index,
        )

    # ---------------------------------------------------------------- run
    def run(self) -> SimulationResult:
        sc = self.scenario
        dt = sc.step_hours
        inputs = self.build_inputs()
        battery = sc.battery.build()
        jobs = sorted(make_jobs(sc.flexible_devices, sc.start, sc.days), key=lambda j: j.earliest)
        next_job = 0
        active: list[Job] = []
        cycle_len = pd.Timedelta(days=sc.tariff.cycle_days)
        cycle_kwh: dict[int, float] = {}
        rows: list[dict] = []

        for t, row in zip(inputs.index, inputs.itertuples(index=False)):
            # flexible jobs that may run now
            while next_job < len(jobs) and jobs[next_job].earliest <= t:
                active.append(jobs[next_job])
                next_job += 1
            active = [j for j in active if t < j.deadline and j.remaining_wh > EPS]

            cycle = int((t - sc.start) // cycle_len)
            obs = Observation(
                time=t,
                step_hours=dt,
                solar_w=float(row.solar_w),
                important_load_w=float(row.important_w),
                grid_available=bool(row.grid_available),
                battery_soc=battery.soc,
                battery_capacity_wh=battery.capacity_wh,
                battery_min_soc=battery.min_soc,
                battery_max_soc=battery.max_soc,
                grid_charger_max_w=sc.grid_charger_max_w,
                jobs=tuple(
                    FlexibleJob(j.name, j.device, j.power_w, j.remaining_wh, j.earliest, j.deadline, j.preferred_start)
                    for j in active
                ),
                cycle_grid_kwh=cycle_kwh.get(cycle, 0.0),
            )
            decision = self.controller.decide(obs)
            flows = self._dispatch(obs, decision, battery, active)
            cycle_kwh[cycle] = cycle_kwh.get(cycle, 0.0) + flows["grid_w"] * dt / 1000.0
            rows.append(
                {
                    "time": t,
                    **{k: getattr(row, k) for k in ("irradiance_wm2", "temp_c", "solar_w", "important_w")},
                    "grid_available": bool(row.grid_available),
                    **flows,
                    "soc": battery.soc,
                    "reason": decision.reason,
                }
            )

        log = pd.DataFrame(rows).set_index("time")
        jobs_df = _jobs_table(jobs)
        name = getattr(self.controller, "name", type(self.controller).__name__)
        return SimulationResult(sc, name, log, jobs_df, summarize(log, jobs_df, sc, name))

    # ---------------------------------------------------------------- one step
    def _dispatch(self, obs: Observation, decision: Decision, battery, active: list[Job]) -> dict:
        dt = obs.step_hours
        grid_on = obs.grid_available
        solar = obs.solar_w

        # flexible devices the brain wants to run now (only jobs that are really active)
        running = [j for j in active if j.name in decision.run_jobs]
        requests = {j.name: min(j.power_w, j.remaining_wh / dt) for j in running}
        flex_req = sum(requests.values())
        imp_req = obs.important_load_w

        # 1. sun feeds the home: important first, then flexible
        solar_imp = min(solar, imp_req)
        solar_flex = min(solar - solar_imp, flex_req)
        surplus = solar - solar_imp - solar_flex
        need_imp, need_flex = imp_req - solar_imp, flex_req - solar_flex

        # 2. the rest comes from the grid or the battery
        grid_load = batt_load = 0.0
        if grid_on and decision.use_grid_for_loads:
            grid_load, need_imp, need_flex = need_imp + need_flex, 0.0, 0.0
        else:
            batt_load = battery.discharge(need_imp + need_flex, dt)
            to_imp = min(batt_load, need_imp)
            need_imp -= to_imp
            need_flex -= batt_load - to_imp
            if grid_on:  # battery could not cover it all: the grid tops up
                grid_load, need_imp, need_flex = need_imp + need_flex, 0.0, 0.0
        need_imp, need_flex = max(0.0, need_imp), max(0.0, need_flex)

        # 3. extra sun charges the battery, the rest is wasted
        solar_batt = battery.charge(surplus, dt)
        solar_wasted = surplus - solar_batt

        # 4. charging from the grid, if the brain asks and the grid is on
        grid_batt = 0.0
        if grid_on and decision.grid_charge_w > 0:
            room = max(0.0, battery.max_charge_w - solar_batt)
            grid_batt = battery.charge(min(decision.grid_charge_w, obs.grid_charger_max_w, room), dt)

        # progress of the flexible jobs (shared in proportion if not fully served)
        flex_served = flex_req - need_flex
        share = flex_served / flex_req if flex_req > EPS else 0.0
        for job in running:
            got_w = requests[job.name] * share
            if got_w > EPS:
                if job.first_run is None:
                    job.first_run = obs.time
                job.done_wh += got_w * dt
                if job.remaining_wh <= 1e-6 and job.finished is None:
                    job.finished = obs.time + pd.Timedelta(hours=dt)

        return {
            "flexible_w": flex_served,
            "flexible_requested_w": flex_req,
            "solar_to_home_w": solar_imp + solar_flex,
            "solar_to_battery_w": solar_batt,
            "solar_wasted_w": solar_wasted,
            "battery_to_home_w": batt_load,
            "grid_to_home_w": grid_load,
            "grid_to_battery_w": grid_batt,
            "grid_w": grid_load + grid_batt,
            "unserved_important_w": need_imp,
            "unserved_flexible_w": need_flex,
        }


def _jobs_table(jobs: list[Job]) -> pd.DataFrame:
    rows = []
    for j in jobs:
        delay = (j.first_run - j.preferred_start) / pd.Timedelta(hours=1) if j.first_run is not None else np.nan
        rows.append(
            {
                "job": j.name,
                "device": j.device,
                "earliest": j.earliest,
                "preferred_start": j.preferred_start,
                "first_run": j.first_run,
                "finished": j.finished,
                "deadline": j.deadline,
                "energy_wh": j.energy_wh,
                "done_wh": j.done_wh,
                "unmet_wh": j.remaining_wh,
                "start_delay_h": delay,
            }
        )
    return pd.DataFrame(rows)
