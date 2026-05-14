"""In-game simulation requests (per-frame tick and player actions)."""

from __future__ import annotations

from dataclasses import dataclass

from requests.base import Request


@dataclass
class TickRequest(Request):
    """Advances simulation by dt seconds."""

    dt: float = 0.0


@dataclass
class MovePlayerRequest(Request):
    """Normalized movement intent (-1..1); service applies speed * dt."""

    ix: float = 0.0
    iy: float = 0.0
    dt: float = 0.0


@dataclass
class MeleeAttackRequest(Request):
    pass


@dataclass
class RangedAttackRequest(Request):
    pass


@dataclass
class PauseGameRequest(Request):
    paused: bool = True


@dataclass
class ResumeGameRequest(Request):
    pass


@dataclass
class RestartGameRequest(Request):
    """Reload current dungeon state."""


@dataclass
class UsePotionRequest(Request):
    """Consume one potion from inventory if hurt."""


@dataclass
class NextDungeonRequest(Request):
    """After victory: same map, higher dungeon tier (scaled enemies)."""
