"""The message format between a device (the simulator in live mode, later the ESP32) and the backend.

Everything is plain JSON: times are ISO strings, numbers are floats. Python's JSON writes floats so they
read back exactly, so a live run through the backend gives the same numbers as a batch run.
"""

from __future__ import annotations

from dataclasses import asdict, fields
from typing import Any

import numpy as np
import pandas as pd

from core.types import Decision, FlexibleJob, Observation

_JOB_TIMES = ("earliest", "deadline", "preferred_start", "latest_start")


def _time(t: Any) -> str | None:
    return None if t is None else pd.Timestamp(t).isoformat()


def _parse_time(s: str | None) -> pd.Timestamp | None:
    return None if s is None else pd.Timestamp(s)


def plain(value: Any) -> Any:
    """numpy numbers and timestamps -> plain JSON values."""
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def observation_to_dict(obs: Observation) -> dict:
    data = {f.name: getattr(obs, f.name) for f in fields(obs) if f.name != "jobs"}
    data["time"] = _time(obs.time)
    data["jobs"] = [
        {**asdict(j), **{k: _time(getattr(j, k)) for k in _JOB_TIMES}} for j in obs.jobs
    ]
    return plain(data)


def observation_from_dict(data: dict) -> Observation:
    jobs = tuple(
        FlexibleJob(**{**j, **{k: _parse_time(j.get(k)) for k in _JOB_TIMES}}) for j in data.get("jobs", [])
    )
    rest = {k: v for k, v in data.items() if k not in ("jobs", "time")}
    return Observation(time=pd.Timestamp(data["time"]), jobs=jobs, **rest)


def decision_to_dict(d: Decision) -> dict:
    return {
        "grid_charge_w": float(d.grid_charge_w),
        "use_grid_for_loads": bool(d.use_grid_for_loads),
        "run_jobs": sorted(d.run_jobs),
        "reason": d.reason,
    }


def decision_from_dict(data: dict) -> Decision:
    return Decision(
        grid_charge_w=float(data.get("grid_charge_w", 0.0)),
        use_grid_for_loads=bool(data.get("use_grid_for_loads", True)),
        run_jobs=frozenset(data.get("run_jobs", ())),
        reason=data.get("reason", ""),
    )
