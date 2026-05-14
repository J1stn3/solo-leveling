"""Enemy chase, patrol pathing, knockback; collision resolution uses world service."""

from __future__ import annotations

import math

import constants as C
from models.enemy_model import EnemyModel
from models.game_model import GameModel
from services import game_world_service as gw


def apply_knockback_decay(e: EnemyModel, dt: float) -> None:
    drag = math.exp(-C.KNOCKBACK_DRAG * dt)
    e.kb_x *= drag
    e.kb_y *= drag
    if abs(e.kb_x) < 1:
        e.kb_x = 0.0
    if abs(e.kb_y) < 1:
        e.kb_y = 0.0


def move_toward_point(
    e: EnemyModel, tx: float, ty: float, dt: float, rects: list[gw.Rect], *, stop_dist: float
) -> bool:
    """Steer enemy toward a world point. Returns True when within ``stop_dist`` of the target."""
    ex, ey = e.center()
    dx = tx - ex
    dy = ty - ey
    dist = math.hypot(dx, dy) or 1.0
    if dist <= stop_dist:
        return True
    dx /= dist
    dy /= dist
    e.facing = (dx, dy)
    step = e.speed * dt
    er = e.rect()
    kb_dx = e.kb_x * dt
    kb_dy = e.kb_y * dt
    nx, ny = gw.resolve_axis(er, dx * step + kb_dx, 0, rects)
    er2 = (nx, ny, er[2], er[3])
    nx, ny = gw.resolve_axis(er2, 0, dy * step + kb_dy, rects)
    e.x, e.y = nx, ny
    e.x = gw.clamp(e.x, 0, C.MAP_W * C.TILE_SIZE - e.w)
    e.y = gw.clamp(e.y, 0, C.MAP_H * C.TILE_SIZE - e.h)
    return False


def move_toward(game: GameModel, e: EnemyModel, tx: float, ty: float, dt: float, rects: list[gw.Rect]) -> None:
    _ = game
    move_toward_point(e, tx, ty, dt, rects, stop_dist=4.0)


def patrol_step(e: EnemyModel, dt: float, rects: list[gw.Rect], *, waypoint_stop: float = 14.0) -> None:
    """Follow closed ``e.patrol`` loop when not chasing the player."""
    if not e.patrol:
        return
    tx, ty = e.patrol[e.patrol_idx % len(e.patrol)]
    if move_toward_point(e, tx, ty, dt, rects, stop_dist=waypoint_stop):
        e.patrol_idx = (e.patrol_idx + 1) % len(e.patrol)


def impulse_away(from_x: float, from_y: float, to_x: float, to_y: float, force: float) -> tuple[float, float]:
    dx, dy = to_x - from_x, to_y - from_y
    d = math.hypot(dx, dy) or 1.0
    return (dx / d * force, dy / d * force)
