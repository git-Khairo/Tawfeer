from __future__ import annotations

from typing import Protocol

from core.types import Decision, Observation


class Controller(Protocol):
    """Any brain: the normal home, the planner, the AI. All plug into the same simulator."""

    name: str

    def decide(self, obs: Observation) -> Decision: ...
