"""Player state (models hold data only; services mutate during simulation)."""

from __future__ import annotations

from dataclasses import dataclass, field

import constants as C

Rect = tuple[float, float, float, float]


@dataclass
class PlayerModel:
    x: float
    y: float
    w: float = float(C.TILE_SIZE)
    h: float = float(C.TILE_SIZE)
    life: float = C.PLAYER_MAX_LIFE
    max_life: float = C.PLAYER_MAX_LIFE
    speed: float = C.PLAYER_SPEED
    dead: bool = False
    facing: tuple[float, float] = (1.0, 0.0)
    hurt_cd: float = 0.0
    stamina: float = C.PLAYER_STAMINA_MAX
    inventory: dict[str, int] = field(default_factory=dict)
    emote_timer: float = 0.0
    saw_enemy: bool = False
    stamina_tick: float = 0.0
    melee_cooldown: float = 0.0
    ranged_cooldown: float = 0.0
    kb_x: float = 0.0
    kb_y: float = 0.0
    anim_attack: float = 0.0
    moving: bool = False

    def rect(self) -> Rect:
        return (self.x, self.y, self.w, self.h)

    def center(self) -> tuple[float, float]:
        return (self.x + self.w * 0.5, self.y + self.h * 0.5)
