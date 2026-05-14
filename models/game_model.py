"""
Aggregate dungeon session state: map entities, FX, dialog flags, camera.
Models are passive; `GamePlayService` updates this graph each tick.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import constants as C

from models.enemy_model import EnemyModel
from models.player_model import PlayerModel

if TYPE_CHECKING:
    pass

Rect = tuple[float, float, float, float]


def _patrol_loop(cx: float, cy: float, half: float) -> list[tuple[float, float]]:
    return [
        (cx - half, cy - half),
        (cx + half, cy - half),
        (cx + half, cy + half),
        (cx - half, cy + half),
    ]


def _patrol_from_object(mo: "MapObject", cx: float, cy: float, half: float) -> list[tuple[float, float]]:
    raw = mo.properties.get("patrol")
    if isinstance(raw, str) and raw.strip():
        pts: list[tuple[float, float]] = []
        for part in raw.split(";"):
            part = part.strip()
            if not part:
                continue
            xy = part.split(",")
            if len(xy) == 2:
                pts.append((mo.x + float(xy[0]), mo.y + float(xy[1])))
        if len(pts) >= 2:
            return pts
    return _patrol_loop(cx, cy, half)


def _enemy_level_multipliers(level: int) -> tuple[float, float]:
    hp = 1.0 + C.ENEMY_HP_SCALE_PER_LEVEL * max(0, level)
    dmg = 1.0 + C.ENEMY_DAMAGE_SCALE_PER_LEVEL * max(0, level)
    return hp, dmg


@dataclass
class MapObject:
    name: str
    x: float
    y: float
    width: float
    height: float
    properties: dict[str, object] = field(default_factory=dict)


@dataclass
class DoorModel:
    x: float
    y: float
    w: float
    h: float
    open: bool = False

    def hit_rect(self) -> Rect:
        return (self.x, self.y + self.h * 0.75, self.w, self.h * 0.25)


@dataclass
class KeyPickupModel:
    x: float
    y: float
    w: float = float(C.TILE_SIZE)
    h: float = float(C.TILE_SIZE)
    taken: bool = False


@dataclass
class PotionModel:
    x: float
    y: float
    w: float = float(C.TILE_SIZE)
    h: float = float(C.TILE_SIZE)
    heal: float = C.POTION_HEAL
    taken: bool = False


@dataclass
class SpikesModel:
    x: float
    y: float
    w: float = float(C.TILE_SIZE)
    h: float = float(C.TILE_SIZE)
    phase: float = 0.0


@dataclass
class TorchModel:
    x: float
    y: float
    empty: bool = False


@dataclass
class ProjectileModel:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    damage: float
    from_player: bool
    ttl: float = 3.0


@dataclass
class MeleeSwingModel:
    x: float
    y: float
    w: float
    h: float
    damage: float
    ttl: float
    hit_ids: set[int] = field(default_factory=set)


@dataclass
class FloatingTextModel:
    x: float
    y: float
    text: str
    ttl: float
    color: str


@dataclass
class GameModel:
    player: PlayerModel = field(default_factory=lambda: PlayerModel(*C.PLAYER_START))
    enemies: list[EnemyModel] = field(default_factory=list)
    doors: list[DoorModel] = field(default_factory=list)
    keys: list[KeyPickupModel] = field(default_factory=list)
    potions: list[PotionModel] = field(default_factory=list)
    spikes: list[SpikesModel] = field(default_factory=list)
    torches: list[TorchModel] = field(default_factory=list)
    wizard_pos: Rect | None = None
    kid_rect: Rect | None = None
    projectiles: list[ProjectileModel] = field(default_factory=list)
    melee_swings: list[MeleeSwingModel] = field(default_factory=list)
    float_text: list[FloatingTextModel] = field(default_factory=list)
    static_collision: list[Rect] = field(default_factory=list)
    time: float = 0.0
    spike_cycle: float = 0.0
    wizard_done: bool = False
    boss_intro_shown: bool = False
    boss_fight_started: bool = False
    boss_summon_idx: int = 0
    boss_summon_timer: float = 0.0
    boss_children: list[EnemyModel] = field(default_factory=list)
    kid_sequence_started: bool = False
    kid_done: bool = False
    camera_zoom: float = 1.0
    camera_target: str = "player"
    camera_smooth_x: float = 0.0
    camera_smooth_y: float = 0.0
    pending_dialog: str | None = None
    dialog_queue: list[tuple[str, str]] = field(default_factory=list)
    dialog_kind: str | None = None
    needs_ui_talk: bool = False
    game_over: bool = False
    victory_pending: bool = False
    paused: bool = False
    levels_cleared: int = 0
    dungeon_level: int = 0
    victory_has_next_dungeon: bool = False

    def reset_from_map(self, collision: list[Rect], objects: list[MapObject]) -> None:
        px, py = C.PLAYER_START
        self.player = PlayerModel(px, py)
        self.enemies.clear()
        self.doors.clear()
        self.keys.clear()
        self.potions.clear()
        self.spikes.clear()
        self.torches.clear()
        self.projectiles.clear()
        self.melee_swings.clear()
        self.float_text.clear()
        self.static_collision = list(collision)
        self.time = 0.0
        self.spike_cycle = 0.0
        self.wizard_done = False
        self.boss_intro_shown = False
        self.boss_fight_started = False
        self.boss_summon_idx = 0
        self.boss_summon_timer = 0.0
        self.boss_children.clear()
        self.kid_sequence_started = False
        self.kid_done = False
        self.camera_zoom = 1.0
        self.camera_target = "player"
        self.camera_smooth_x, self.camera_smooth_y = float(px), float(py)
        self.pending_dialog = None
        self.dialog_queue.clear()
        self.dialog_kind = None
        self.needs_ui_talk = False
        self.game_over = False
        self.victory_pending = False
        self.victory_has_next_dungeon = False
        self.paused = False
        self.wizard_pos = None
        self.kid_rect = None

        hp_m, dmg_m = _enemy_level_multipliers(self.dungeon_level)

        for mo in objects:
            name = mo.name
            x, y, w, h = mo.x, mo.y, mo.width, mo.height
            if name == "door":
                self.doors.append(DoorModel(x, y, w, h))
            elif name == "key":
                self.keys.append(KeyPickupModel(x, y))
            elif name == "potion":
                self.potions.append(PotionModel(x, y))
            elif name == "spikes":
                self.spikes.append(SpikesModel(x, y, phase=random.random()))
            elif name.startswith("torch"):
                self.torches.append(TorchModel(x, y, empty=name == "torch_empty"))
            elif name == "wizard":
                self.wizard_pos = (x, y, w, h)
            elif name == "kid":
                self.kid_rect = (x, y, w, h)
            elif name == "boss":
                self.enemies.append(
                    EnemyModel(
                        x=x,
                        y=y,
                        w=C.TILE_SIZE * 1.5,
                        h=C.TILE_SIZE * 1.7,
                        life=C.BOSS_LIFE * hp_m,
                        max_life=C.BOSS_LIFE * hp_m,
                        speed=C.BOSS_SPEED,
                        kind="boss",
                        vision=C.BOSS_VISION,
                        damage=C.BOSS_ATTACK * dmg_m,
                        attack_interval=C.BOSS_ATTACK_INTERVAL,
                    )
                )
            elif name == "goblin":
                cx, cy = x + w * 0.5, y + h * 0.5
                patrol = _patrol_from_object(mo, cx, cy, C.GOBLIN_PATROL_HALF)
                self.enemies.append(
                    EnemyModel(
                        x=x,
                        y=y,
                        w=C.TILE_SIZE * 0.8,
                        h=C.TILE_SIZE * 0.8,
                        life=C.GOBLIN_LIFE * hp_m,
                        max_life=C.GOBLIN_LIFE * hp_m,
                        speed=C.GOBLIN_SPEED,
                        kind="goblin",
                        vision=C.GOBLIN_VISION,
                        damage=C.GOBLIN_ATTACK * dmg_m,
                        attack_interval=C.GOBLIN_ATTACK_INTERVAL,
                        patrol=patrol,
                    )
                )
            elif name == "imp":
                cx, cy = x + w * 0.5, y + h * 0.5
                patrol = _patrol_from_object(mo, cx, cy, C.IMP_PATROL_HALF)
                self.enemies.append(
                    EnemyModel(
                        x=x,
                        y=y,
                        w=C.TILE_SIZE * 0.8,
                        h=C.TILE_SIZE * 0.8,
                        life=C.IMP_LIFE * hp_m,
                        max_life=C.IMP_LIFE * hp_m,
                        speed=C.IMP_SPEED,
                        kind="imp",
                        vision=C.IMP_VISION,
                        damage=C.IMP_ATTACK * dmg_m,
                        attack_interval=C.IMP_ATTACK_INTERVAL,
                        patrol=patrol,
                    )
                )
            elif name == "mini_boss":
                self.enemies.append(
                    EnemyModel(
                        x=x,
                        y=y,
                        w=C.TILE_SIZE * 0.68,
                        h=C.TILE_SIZE * 0.93,
                        life=C.MINI_LIFE * hp_m,
                        max_life=C.MINI_LIFE * hp_m,
                        speed=C.MINI_SPEED,
                        kind="mini_boss",
                        vision=C.MINI_VISION_CHASE,
                        damage=C.MINI_MELEE * dmg_m,
                        attack_interval=C.MINI_MELEE_INTERVAL,
                    )
                )
        for i, e in enumerate(self.enemies):
            e.eid = i
        cx, cy = self.player.center()
        self.camera_smooth_x, self.camera_smooth_y = cx, cy

    def in_dialog(self) -> bool:
        return bool(self.pending_dialog or self.dialog_queue)
