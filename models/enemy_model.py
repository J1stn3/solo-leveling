"""Enemy state."""

from __future__ import annotations

from dataclasses import dataclass, field

Rect = tuple[float, float, float, float]


@dataclass
class EnemyModel:
    x: float
    y: float
    w: float
    h: float
    life: float
    max_life: float
    speed: float
    dead: bool = False
    facing: tuple[float, float] = (1.0, 0.0)
    hurt_cd: float = 0.0
    kind: str = ""
    attack_cd: float = 0.0
    vision: float = 128.0
    damage: float = 10.0
    attack_interval: float = 0.5
    is_boss_child: bool = False
    eid: int = 0
    kb_x: float = 0.0
    kb_y: float = 0.0
    death_anim: float = 0.0
    patrol: list[tuple[float, float]] = field(default_factory=list)
    patrol_idx: int = 0

    def rect(self) -> Rect:
        return (self.x, self.y, self.w, self.h)

    def center(self) -> tuple[float, float]:
        return (self.x + self.w * 0.5, self.y + self.h * 0.5)
