"""Sprite sheet → PNG bytes cache for Flet Canvas."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from PIL import Image

_cache: dict[tuple[Any, ...], bytes] = {}


def sheet_frame_png(path: Path, x: int, y: int, w: int, h: int) -> bytes | None:
    if not path.is_file():
        return None
    key = (str(path), x, y, w, h)
    if key in _cache:
        return _cache[key]
    try:
        im = Image.open(path).convert("RGBA")
        crop = im.crop((x, y, x + w, y + h))
        bio = io.BytesIO()
        crop.save(bio, format="PNG")
        data = bio.getvalue()
    except OSError:
        return None
    _cache[key] = data
    return data


def animation_pngs(path: Path, frame_size: tuple[int, int], count: int) -> list[bytes | None]:
    w, h = frame_size
    return [sheet_frame_png(path, i * w, 0, w, h) for i in range(count)]
