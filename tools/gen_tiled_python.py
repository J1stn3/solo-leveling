#!/usr/bin/env python3
"""
Emit ``resources/tiled/map_bundle_data.py`` from ``assets/images/tiled/map.json`` +
``tileSet.json``. Run from repo root after editing the Tiled JSON exports:

    python tools/gen_tiled_python.py
"""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TILED = ROOT / "assets" / "images" / "tiled"
OUT = ROOT / "resources" / "tiled" / "map_bundle_data.py"


def _parse_object_properties(o: dict) -> dict[str, object]:
    out: dict[str, object] = {}
    for pr in o.get("properties") or []:
        if isinstance(pr, dict) and "name" in pr:
            out[str(pr["name"])] = pr.get("value")
    return out


def _tile_rects_from_tileset(data: dict) -> dict[int, list[tuple[float, float, float, float]]]:
    out: dict[int, list[tuple[float, float, float, float]]] = {}
    for tile in data.get("tiles", []):
        tid = int(tile["id"])
        og = tile.get("objectgroup")
        if not og:
            continue
        rects: list[tuple[float, float, float, float]] = []
        for obj in og.get("objects", []):
            rects.append(
                (
                    float(obj.get("x", 0)),
                    float(obj.get("y", 0)),
                    float(obj.get("width", 0)),
                    float(obj.get("height", 0)),
                )
            )
        if rects:
            out[tid] = rects
    return out


def main() -> None:
    map_path = TILED / "map.json"
    ts_path = TILED / "tileSet.json"
    if not map_path.is_file() or not ts_path.is_file():
        raise SystemExit(f"Missing {map_path} or {ts_path}")

    m = json.loads(map_path.read_text(encoding="utf-8"))
    ts = json.loads(ts_path.read_text(encoding="utf-8"))

    first_gid = 1
    for tss in m.get("tilesets", []):
        if "firstgid" in tss:
            first_gid = int(tss["firstgid"])
            break

    layers: dict[str, list[int]] = {}
    for layer in m.get("layers", []):
        if layer.get("type") == "tilelayer":
            layers[str(layer["name"])] = [int(x) for x in layer["data"]]

    objects: list[dict[str, object]] = []
    for layer in m.get("layers", []):
        if layer.get("type") == "objectgroup" and layer.get("name") == "objects":
            for o in layer.get("objects", []):
                objects.append(
                    {
                        "name": str(o.get("name", "")),
                        "x": float(o.get("x", 0)),
                        "y": float(o.get("y", 0)),
                        "width": float(o.get("width", 0)),
                        "height": float(o.get("height", 0)),
                        "properties": _parse_object_properties(o),
                    }
                )

    tile_collision = _tile_rects_from_tileset(ts)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    header = (
        '"""Tiled map + tile collision hulls (generated — edit JSON then run '
        "tools/gen_tiled_python.py).\"\"\"\n\n"
        f"FIRST_GID = {first_gid}\n\n"
        "LAYERS: dict[str, list[int]] = "
    )
    body = repr(layers)
    mid = "\n\nTILE_COLLISION: dict[int, list[tuple[float, float, float, float]]] = "
    body2 = repr(tile_collision)
    tail = "\n\nOBJECTS: list[dict[str, object]] = " + repr(objects) + "\n"

    text = header + body + mid + body2 + tail
    # ``repr`` of floats may use ``480.0``; normalize small integers for readability (optional).
    OUT.write_text(text, encoding="utf-8")
    print(f"Wrote {OUT} ({len(text) // 1024} KiB)")


if __name__ == "__main__":
    main()
