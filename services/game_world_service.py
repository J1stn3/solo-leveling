"""
World geometry: Tiled data from ``resources.tiled.map_bundle_data``, static collision, AABB helpers.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import constants as C
from models.game_model import MapObject

Rect = tuple[float, float, float, float]


def flet_root() -> Path:
    return Path(__file__).resolve().parents[1]


def resolve_asset(*parts: str) -> Path:
    """Prefer bundled `flet_app/assets/`, fall back to Flutter project assets."""
    local = flet_root() / "assets" / Path(*parts)
    if local.is_file():
        return local
    ref = (
        flet_root().parent
        / "darkness_dungeon-master"
        / "darkness_dungeon-master"
        / "assets"
        / Path(*parts)
    )
    return ref


def aabb_overlap(a: Rect, b: Rect) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def resolve_axis(r: Rect, dx: float, dy: float, rects: list[Rect]) -> tuple[float, float]:
    x, y, w, h = r
    nx, ny = x + dx, y + dy
    nr = (nx, ny, w, h)
    for bx in rects:
        if aabb_overlap(nr, bx):
            return x, y
    return nx, ny


def _build_static_collision(
    mapa: list[int],
    first_gid: int,
    local_collide: dict[int, list[tuple[float, float, float, float]]],
) -> list[Rect]:
    collision: list[Rect] = []
    for j in range(C.MAP_H):
        for i in range(C.MAP_W):
            idx = j * C.MAP_W + i
            gid = mapa[idx] if idx < len(mapa) else 0
            if gid <= 0:
                continue
            lid = gid - first_gid
            rects = local_collide.get(lid)
            if not rects:
                continue
            wx = i * C.TILE_SIZE
            wy = j * C.TILE_SIZE
            for rx, ry, rw, rh in rects:
                collision.append(
                    (
                        wx + rx * C.SCALE,
                        wy + ry * C.SCALE,
                        rw * C.SCALE,
                        rh * C.SCALE,
                    )
                )
    return collision


def load_tiled_bundle() -> dict[str, Any]:
    from resources.tiled import map_bundle_data as mbd

    layers = {k: list(v) for k, v in mbd.LAYERS.items()}
    first_gid = mbd.FIRST_GID
    mapa = layers.get("mapa", [])
    collision = _build_static_collision(mapa, first_gid, mbd.TILE_COLLISION)

    objects: list[MapObject] = []
    for o in mbd.OBJECTS:
        raw_props = o.get("properties") or {}
        props: dict[str, object] = (
            {str(k): v for k, v in raw_props.items()} if isinstance(raw_props, dict) else {}
        )
        objects.append(
            MapObject(
                name=str(o["name"]),
                x=float(o["x"]),
                y=float(o["y"]),
                width=float(o["width"]),
                height=float(o["height"]),
                properties=props,
            )
        )

    src_path = Path(mbd.__file__).resolve()

    return {
        "layers": layers,
        "objects": objects,
        "collision": collision,
        "first_gid": first_gid,
        "tileset_png": resolve_asset("images", "tiled", "tile_set.png"),
        "map_path": src_path,
    }


def visible_tile_span(
    cam_x: float, cam_y: float, view_w: float, view_h: float, zoom: float, margin_tiles: int
) -> tuple[int, int, int, int]:
    """Returns inclusive (i0, i1, j0, j1) tile indices to draw for performance."""
    half_w = (view_w * 0.5) / zoom / C.TILE_SIZE
    half_h = (view_h * 0.5) / zoom / C.TILE_SIZE
    i0 = int(math.floor(cam_x / C.TILE_SIZE - half_w)) - margin_tiles
    i1 = int(math.ceil(cam_x / C.TILE_SIZE + half_w)) + margin_tiles
    j0 = int(math.floor(cam_y / C.TILE_SIZE - half_h)) - margin_tiles
    j1 = int(math.ceil(cam_y / C.TILE_SIZE + half_h)) + margin_tiles
    i0 = clamp(i0, 0, C.MAP_W - 1)
    i1 = clamp(i1, 0, C.MAP_W - 1)
    j0 = clamp(j0, 0, C.MAP_H - 1)
    j1 = clamp(j1, 0, C.MAP_H - 1)
    if i1 < i0:
        i0, i1 = i1, i0
    if j1 < j0:
        j0, j1 = j1, j0
    return i0, i1, j0, j1
