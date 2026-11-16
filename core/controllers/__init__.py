"""The brains (controllers). Every brain gets an Observation and returns a Decision."""

from core.controllers.base import Controller
from core.controllers.normal_home import NormalHomeController

CONTROLLERS: dict[str, type] = {
    NormalHomeController.name: NormalHomeController,
}


def make_controller(name: str) -> Controller:
    try:
        return CONTROLLERS[name]()
    except KeyError:
        raise ValueError(f"Unknown controller '{name}'. Available: {', '.join(CONTROLLERS)}") from None


__all__ = ["Controller", "NormalHomeController", "CONTROLLERS", "make_controller"]
