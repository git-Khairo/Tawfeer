"""Level 1 of the experiment: how a typical Syrian home works today."""

from __future__ import annotations

from core.types import Decision, Observation


class NormalHomeController:
    """The "before" home that every other brain is compared against.

    - When government electricity comes, the inverter runs the home from the grid
      and charges the battery to full, without thinking about tomorrow's sun.
    - When the grid is off, the home runs from the sun and the battery.
    - Flexible devices (water heater, washing machine, pump) run at the family's
      usual time, whatever the sun or the grid is doing.
    """

    name = "normal_home"

    def decide(self, obs: Observation) -> Decision:
        run = frozenset(job.name for job in obs.jobs if obs.time >= job.preferred_start)

        if obs.grid_available:
            full = obs.battery_soc >= obs.battery_max_soc - 1e-6
            return Decision(
                grid_charge_w=0.0 if full else obs.grid_charger_max_w,
                use_grid_for_loads=True,
                run_jobs=run,
                reason=(
                    "Grid is on: run the home from the grid"
                    + ("." if full else " and charge the battery to full.")
                ),
            )

        return Decision(
            grid_charge_w=0.0,
            use_grid_for_loads=False,
            run_jobs=run,
            reason="Grid is off: run the home from the sun and the battery.",
        )
