"""Single full-frame PNG for Flet Image/Canvas — one bitmap per frame (no per-tile shape churn)."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

import constants as C
from models.enemy_model import EnemyModel
from models.game_model import GameModel
from models.player_model import PlayerModel
from services import game_world_service as gw
from services.game_world_service import resolve_asset
from services.sprite_service import animation_pngs, sheet_frame_png

_TILESET_COLS = 7
_TS = 16

_tileset_pil: dict[str, Image.Image] = {}
_bytes_pil: dict[int, Image.Image] = {}


def _tileset_image(path: Path) -> Image.Image | None:
    s = str(path)
    im = _tileset_pil.get(s)
    if im is not None:
        return im
    if not path.is_file():
        return None
    im = Image.open(path).convert("RGBA")
    _tileset_pil[s] = im
    return im


def _pil_from_png_bytes(b: bytes | None) -> Image.Image | None:
    if not b:
        return None
    k = hashlib.md5(b, usedforsecurity=False).hexdigest()
    cached = _bytes_pil.get(k)
    if cached is not None:
        return cached
    im = Image.open(io.BytesIO(b)).convert("RGBA")
    _bytes_pil[k] = im
    return im


def _tile_crop(tileset: Image.Image, gid: int, first_gid: int) -> Image.Image | None:
    if gid <= 0:
        return None
    lid = gid - first_gid
    col = lid % _TILESET_COLS
    row = lid // _TILESET_COLS
    x0, y0 = col * _TS, row * _TS
    return tileset.crop((x0, y0, x0 + _TS, y0 + _TS))


def _player_frame_pil(p: PlayerModel, t: float) -> Image.Image | None:
    if p.anim_attack > 0:
        fx, fy = p.facing[0], p.facing[1]
        if abs(fx) >= abs(fy):
            fn = "atack_effect_left.png" if fx < 0 else "atack_effect_right.png"
        else:
            fn = "atack_effect_top.png" if fy < 0 else "atack_effect_bottom.png"
        path = resolve_asset("images", "player", fn)
        frames = animation_pngs(path, (16, 16), 6)
        if frames and frames[0]:
            return _pil_from_png_bytes(frames[int(t * 6) % 6])
    left = p.facing[0] < 0
    if p.moving:
        base = "knight_run_left.png" if left else "knight_run.png"
        path = resolve_asset("images", "player", base)
        frames = animation_pngs(path, (16, 16), 6)
    else:
        base = "knight_idle_left.png" if left else "knight_idle.png"
        path = resolve_asset("images", "player", base)
        n = 6 if left else 4
        frames = animation_pngs(path, (16, 16), n)
    if not frames or frames[0] is None:
        return None
    return _pil_from_png_bytes(frames[int(t * 3) % len(frames)])


def _enemy_frame_pil(e: EnemyModel, t: float) -> Image.Image | None:
    if e.dead and e.death_anim > 0:
        path = resolve_asset("images", "smoke_explosin.png")
        frames = animation_pngs(path, (16, 16), 6)
        if frames and frames[0]:
            return _pil_from_png_bytes(frames[int(t * 5) % 6])
    left = e.facing[0] < 0
    if e.kind == "goblin":
        base = "enemy/goblin/goblin_idle_left.png" if left else "enemy/goblin/goblin_idle.png"
        size, n = (16, 16), 6
    elif e.kind == "imp":
        base = "enemy/imp/imp_idle_left.png" if left else "enemy/imp/imp_idle.png"
        size, n = (16, 16), 4
    elif e.kind == "mini_boss":
        base = "enemy/mini_boss/mini_boss_idle_left.png" if left else "enemy/mini_boss/mini_boss_idle.png"
        size, n = (16, 24), 4
    elif e.kind == "boss":
        base = "enemy/boss/boss_idle_left.png" if left else "enemy/boss/boss_idle.png"
        size, n = (32, 36), 4
    else:
        return None
    path = resolve_asset("images", base)
    frames = animation_pngs(path, size, n)
    if not frames or frames[0] is None:
        return None
    return _pil_from_png_bytes(frames[int(t * 3) % len(frames)])


def _paste_scaled(out: Image.Image, src: Image.Image | None, x: float, y: float, dw: float, dh: float) -> None:
    if src is None:
        return
    tw = max(1, int(round(dw)))
    th = max(1, int(round(dh)))
    scaled = src.resize((tw, th), Image.Resampling.NEAREST)
    xi, yi = int(round(x)), int(round(y))
    if xi >= out.width or yi >= out.height or xi + tw <= 0 or yi + th <= 0:
        return
    out.alpha_composite(scaled, (xi, yi))


def _hex_to_rgba(s: str) -> tuple[int, int, int, int]:
    h = s.strip().lstrip("#")
    if len(h) == 6:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return (r, g, b, 255)
    if len(h) == 8:
        # CSS-style #RRGGBBAA (not #AARRGGBB)
        r, g, b, a = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16)
        return (r, g, b, a)
    return (255, 255, 255, 255)


_PNG_OUT = io.BytesIO()


def render_game_frame_png(
    game: GameModel,
    tiled: dict[str, Any],
    tileset_path: Path,
    view_w: int,
    view_h: int,
) -> bytes:
    """Rasterize the visible world into one PNG (same layout as the old multi-shape Canvas)."""
    vw = max(1, int(view_w))
    vh = max(1, int(view_h))
    out = Image.new("RGBA", (vw, vh), (33, 33, 33, 255))
    draw = ImageDraw.Draw(out)

    ccx, ccy = game.camera_smooth_x, game.camera_smooth_y
    # Snap for rasterization: sub-pixel camera drift changes every PNG byte and forces
    # constant Flet Image reloads on Windows (visible flicker). World-space snap is enough
    # for pixel art; lerp still runs in sim for smooth entity motion inside the frame.
    _snap = C.TILE_SIZE * 0.5
    ccx = round(ccx / _snap) * _snap
    ccy = round(ccy / _snap) * _snap
    z = game.camera_zoom
    ox = vw * 0.5 - ccx * z
    oy = vh * 0.5 - ccy * z

    def w2s(wx: float, wy: float) -> tuple[float, float]:
        return (wx * z + ox, wy * z + oy)

    first_gid = int(tiled["first_gid"])
    mapa = tiled["layers"].get("mapa", [])
    deco = tiled["layers"].get("decorations", [])
    i0, i1, j0, j1 = gw.visible_tile_span(ccx, ccy, vw, vh, z, C.VIEW_MARGIN_TILES)

    tileset = _tileset_image(tileset_path)

    for j in range(j0, j1 + 1):
        for i in range(i0, i1 + 1):
            idx = j * C.MAP_W + i
            gid = mapa[idx] if idx < len(mapa) else 0
            wx = i * C.TILE_SIZE
            wy = j * C.TILE_SIZE
            sx, sy = w2s(wx, wy)
            tw = C.TILE_SIZE * z
            if tileset and gid > 0:
                crop = _tile_crop(tileset, gid, first_gid)
                if crop is not None:
                    _paste_scaled(out, crop, sx, sy, tw, tw)
                elif gid > 0:
                    x0, y0 = int(round(sx)), int(round(sy))
                    x1, y1 = int(round(sx + tw)), int(round(sy + tw))
                    draw.rectangle([x0, y0, x1, y1], fill=(109, 76, 65, 255))
            elif gid > 0:
                x0, y0 = int(round(sx)), int(round(sy))
                x1, y1 = int(round(sx + tw)), int(round(sy + tw))
                draw.rectangle([x0, y0, x1, y1], fill=(109, 76, 65, 255))

    for j in range(j0, j1 + 1):
        for i in range(i0, i1 + 1):
            idx = j * C.MAP_W + i
            gid = deco[idx] if idx < len(deco) else 0
            if gid <= 0 or not tileset:
                continue
            wx = i * C.TILE_SIZE
            wy = j * C.TILE_SIZE
            sx, sy = w2s(wx, wy)
            tw = C.TILE_SIZE * z
            crop = _tile_crop(tileset, gid, first_gid)
            if crop is not None:
                _paste_scaled(out, crop, sx, sy, tw, tw)

    # Torch visuals come from the Tiled "decorations" layer (already drawn above).
    # Drawing the animated torch_spritesheet again on the same cells stacks semi-transparent
    # glow and causes visible shimmer/flicker next to moving sprites.

    for d in game.doors:
        if d.open:
            continue
        path = resolve_asset("images", "items", "door_closed.png")
        png = sheet_frame_png(path, 0, 0, 32, 32)
        pil = _pil_from_png_bytes(png)
        sx, sy = w2s(d.x, d.y)
        _paste_scaled(out, pil, sx, sy, d.w * z, d.h * z)

    for k in game.keys:
        if k.taken:
            continue
        path = resolve_asset("images", "items", "key_silver.png")
        png = sheet_frame_png(path, 0, 0, 16, 16)
        pil = _pil_from_png_bytes(png)
        sx, sy = w2s(k.x, k.y)
        tw = C.TILE_SIZE * z
        _paste_scaled(out, pil, sx, sy, tw, tw)

    for pot in game.potions:
        if pot.taken:
            continue
        path = resolve_asset("images", "items", "potion_red.png")
        png = sheet_frame_png(path, 0, 0, 16, 16)
        pil = _pil_from_png_bytes(png)
        sx, sy = w2s(pot.x, pot.y)
        tw = C.TILE_SIZE * z
        _paste_scaled(out, pil, sx, sy, tw, tw)

    for sp in game.spikes:
        path = resolve_asset("images", "items", "spikes.png")
        frames = animation_pngs(path, (16, 16), 10)
        if frames and frames[0]:
            fr = _pil_from_png_bytes(frames[0])
            sx, sy = w2s(sp.x, sp.y)
            tw = C.TILE_SIZE * z
            _paste_scaled(out, fr, sx, sy, tw, tw)

    if game.wizard_pos:
        wx, wy, ww, wh = game.wizard_pos
        path = resolve_asset("images", "npc", "wizard_idle_left.png")
        frames = animation_pngs(path, (16, 22), 4)
        if frames and frames[0]:
            fr = _pil_from_png_bytes(frames[int(game.time * 2) % 4])
            sx, sy = w2s(wx, wy)
            _paste_scaled(out, fr, sx, sy, ww * z, wh * z)

    if game.kid_rect:
        kx, ky, kw, kh = game.kid_rect
        path = resolve_asset("images", "npc", "kid_idle_left.png")
        frames = animation_pngs(path, (16, 22), 4)
        if frames and frames[0]:
            fr = _pil_from_png_bytes(frames[int(game.time * 2) % 4])
            sx, sy = w2s(kx, ky)
            _paste_scaled(out, fr, sx, sy, kw * z, kh * z)

    mw, mh = C.MAP_W * C.TILE_SIZE, C.MAP_H * C.TILE_SIZE
    _draw_margin = C.TILE_SIZE * 3

    for e in game.enemies:
        if e.dead and e.death_anim <= 0:
            continue
        if e.x + e.w < -_draw_margin or e.x > mw + _draw_margin or e.y + e.h < -_draw_margin or e.y > mh + _draw_margin:
            continue
        pil = _enemy_frame_pil(e, game.time)
        sx, sy = w2s(e.x, e.y)
        sw, sh = e.w * z, e.h * z
        if pil is not None:
            _paste_scaled(out, pil, sx, sy, sw, sh)
        else:
            x0, y0 = int(round(sx)), int(round(sy))
            x1, y1 = int(round(sx + sw)), int(round(sy + sh))
            draw.rectangle([x0, y0, x1, y1], fill=(239, 83, 80, 255))

    p = game.player
    if not p.dead:
        pil = _player_frame_pil(p, game.time)
        sx, sy = w2s(p.x, p.y)
        sw, sh = p.w * z, p.h * z
        if pil is not None:
            _paste_scaled(out, pil, sx, sy, sw, sh)
        else:
            x0, y0 = int(round(sx)), int(round(sy))
            x1, y1 = int(round(sx + sw)), int(round(sy + sh))
            draw.rectangle([x0, y0, x1, y1], fill=(100, 181, 246, 255))
        if p.emote_timer > 0:
            ep = resolve_asset("images", "emote", "emote_exclamacao.png")
            frames = animation_pngs(ep, (32, 32), 8)
            if frames and frames[0]:
                fr = _pil_from_png_bytes(frames[int(game.time * 2) % 8])
                ex, ey = w2s(p.x + 18, p.y - 6)
                _paste_scaled(out, fr, ex, ey, 16 * z, 16 * z)

    for proj in game.projectiles:
        px, py = proj.x - proj.radius, proj.y - proj.radius
        pr = proj.radius * 2
        if px + pr < -_draw_margin or px > mw + _draw_margin or py + pr < -_draw_margin or py > mh + _draw_margin:
            continue
        path = resolve_asset("images", "player", "fireball_right.png")
        frames = animation_pngs(path, (23, 23), 3)
        if frames and frames[0]:
            fr = _pil_from_png_bytes(frames[int(game.time * 5) % 3])
            sx, sy = w2s(proj.x - proj.radius, proj.y - proj.radius)
            d = proj.radius * 2 * z
            _paste_scaled(out, fr, sx, sy, d, d)

    # Melee hitboxes are logic-only (no overlay).

    for ftm in game.float_text:
        sx, sy = w2s(ftm.x, ftm.y)
        draw.text((int(round(sx)), int(round(sy))), ftm.text, fill=_hex_to_rgba(ftm.color))

    _PNG_OUT.seek(0)
    _PNG_OUT.truncate(0)
    out.save(_PNG_OUT, format="PNG", compress_level=3)
    return _PNG_OUT.getvalue()


def blank_frame_png(width: int, height: int) -> bytes:
    w, h = max(1, int(width)), max(1, int(height))
    out = Image.new("RGBA", (w, h), (33, 33, 33, 255))
    bio = io.BytesIO()
    out.save(bio, format="PNG", compress_level=9)
    return bio.getvalue()
