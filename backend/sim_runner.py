"""Starts the virtual home (python -m simulator.live) as its own process, like plugging in a device."""

from __future__ import annotations

import json
import subprocess
import sys

from backend.hub import REPO_ROOT, scenario_file


class SimRunner:
    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self, api: str, device_id: str, scenario: str, start: str | None, days: int | None,
              seed: int | None, speed: float | None, settings: dict | None = None) -> None:
        self.stop()
        cmd = [sys.executable, "-m", "simulator.live", "--api", api, "--device", device_id,
               "--scenario", str(scenario_file(scenario)), "--speed", str(speed or 0)]
        if start:
            cmd += ["--start", start]
        if days:
            cmd += ["--days", str(days)]
        if seed is not None:
            cmd += ["--seed", str(seed)]
        if settings:
            cmd += ["--settings", json.dumps(settings)]
        self.proc = subprocess.Popen(cmd, cwd=REPO_ROOT)

    def stop(self, wait: float = 3.0) -> None:
        if self.running:
            self.proc.terminate()
            try:
                self.proc.wait(wait)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
