"""The engine: a clock that ticks every step (15 minutes) and moves energy around the home.

Order of energy flow in every step:
1. The sun feeds the home (important devices first, then flexible devices).
2. What is still missing comes from the grid (if it is on and the brain says so) or from the battery.
   If the battery runs out and the grid is on, the grid tops up.
3. Extra sun charges the battery; whatever the battery cannot take is wasted.
4. If the grid is on and the brain asks for it, the battery charges from the grid (inverter charger limit).

If the scenario sets grid.max_w, the grid gives at most that much power in total (home first, then charging).
grid.charger_efficiency is the charger's loss: the meter counts more grid energy than reaches the battery.
grid.loads_via_charger (the 12V model) means the grid reaches the devices only through the charger, so there
are two states only: charger on (grid runs the devices, the rest charges the battery) or charger off.
A flexible job that cannot be paused must start early enough to finish by its deadline, and then keeps
running whatever the brain says; it gets power before the other flexible jobs.
"""

from __future__ import annotations

import math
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
        weather_rng, _, grid_rng = (np.random.default_rng(s) for s in np.random.SeedSequence(sc.seed).spawn(3))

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
                "important_w": important_load_w(sc.important_devices, index, sc.seed),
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
                    FlexibleJob(j.name, j.device, j.power_w, j.remaining_wh, j.earliest, j.deadline,
                                j.preferred_start, j.interruptible, j.must_continue, _latest_start(j, dt))
                    for j in active
                ),
                cycle_grid_kwh=cycle_kwh.get(cycle, 0.0),
                grid_max_w=sc.grid_max_w,
                grid_loads_via_charger=sc.grid_loads_via_charger,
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

        # flexible devices to run now: the ones the brain chose, plus started jobs that cannot be paused.
        # A job that cannot be paused may only start if it can still finish before its deadline.
        def may_run(j: Job) -> bool:
            if j.must_continue:
                return True
            if j.name not in decision.run_jobs:
                return False
            latest = _latest_start(j, dt)
            return latest is None or obs.time <= latest

        running = [j for j in active if may_run(j)]
        priority = {j.name for j in running if j.must_continue}  # served first among flexible jobs
        requests = {j.name: min(j.power_w, j.remaining_wh / dt) for j in running}
        flex_req = sum(requests.values())
        imp_req = obs.important_load_w

        # 1. sun feeds the home: important first, then flexible
        solar_imp = min(solar, imp_req)
        solar_flex = min(solar - solar_imp, flex_req)
        surplus = solar - solar_imp - solar_flex
        need_imp, need_flex = imp_req - solar_imp, flex_req - solar_flex
        need = need_imp + need_flex

        # 2. the rest comes from the grid or the battery
        grid_cap = (math.inf if obs.grid_max_w is None else obs.grid_max_w) if grid_on else 0.0
        via_charger = grid_on and obs.grid_loads_via_charger
        charger_on = via_charger and (decision.use_grid_for_loads or decision.grid_charge_w > 0)
        if (grid_on and decision.use_grid_for_loads and not via_charger) or charger_on:
            grid_load = min(need, grid_cap)
            batt_load = battery.discharge(need - grid_load, dt)  # only if the grid connection is too small
        else:
            batt_load = battery.discharge(need, dt)
            # battery could not cover it all: the grid tops up (not possible when the charger is off)
            grid_load = 0.0 if via_charger else min(need - batt_load, grid_cap)
        served = grid_load + batt_load
        to_imp = min(served, need_imp)  # important devices are served first
        need_imp = max(0.0, need_imp - to_imp)
        need_flex = max(0.0, need_flex - (served - to_imp))

        # 3. extra sun charges the battery, the rest is wasted
        solar_batt = battery.charge(surplus, dt)
        solar_wasted = surplus - solar_batt

        # 4. charging from the grid, if the brain asks and the grid is on
        grid_batt = 0.0
        wanted = obs.grid_charger_max_w if charger_on else (decision.grid_charge_w if not via_charger else 0.0)
        if grid_on and wanted > 0:  # with the charger on, the 12V charger puts all that is left into the battery
            room = max(0.0, battery.max_charge_w - solar_batt)
            grid_room = max(0.0, grid_cap - grid_load)
            grid_batt = battery.charge(min(wanted, obs.grid_charger_max_w, room, grid_room), dt)

        # what the meter counts: the charger's loss on top (and on the devices too when they use the charger)
        eff = self.scenario.grid_charger_efficiency
        grid_metered = grid_batt / eff + (grid_load / eff if via_charger else grid_load)

        # progress of the flexible jobs: jobs that cannot be paused first, then the others share what is left
        flex_served = flex_req - need_flex
        prio_req = sum(requests[n] for n in priority)
        prio_share = min(1.0, flex_served / prio_req) if prio_req > EPS else 0.0
        rest = max(0.0, flex_served - prio_req * prio_share)
        other_req = flex_req - prio_req
        other_share = min(1.0, rest / other_req) if other_req > EPS else 0.0
        for job in running:
            got_w = requests[job.name] * (prio_share if job.name in priority else other_share)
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
            "grid_loss_w": grid_metered - grid_load - grid_batt,
            "grid_w": grid_metered,
            "unserved_important_w": need_imp,
            "unserved_flexible_w": need_flex,
        }


def _latest_start(job: Job, step_hours: float) -> pd.Timestamp | None:
    """Last step at which a job that cannot be paused can still start and finish by its deadline."""
    if job.interruptible or job.first_run is not None:
        return None
    steps = math.ceil(job.remaining_wh / job.power_w / step_hours - 1e-9)
    return job.deadline - pd.Timedelta(hours=steps * step_hours)


def _jobs_table(jobs: list[Job]) -> pd.DataFrame:
    rows = []
    for j in jobs:
        delay = (j.first_run - j.preferred_start) / pd.Timedelta(hours=1) if j.first_run is not None else np.nan
        usual_end = j.preferred_start + pd.Timedelta(hours=j.energy_wh / j.power_w)
        end = j.finished if j.finished is not None else j.deadline  # unfinished jobs count as late as possible
        late_finish = max(0.0, (end - usual_end) / pd.Timedelta(hours=1))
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
                "late_finish_h": late_finish,
            }
        )
    return pd.DataFrame(rows)
