"""
Copy reference Flutter project `assets/` into `flet_app/assets/` for a standalone bundle.

Run from repo root:
  python flet_app/tools/sync_assets_from_flutter.py

Or from `flet_app/`:
  python tools/sync_assets_from_flutter.py
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path


def main() -> int:
    here = Path(__file__).resolve()
    flet_root = here.parents[1]
    repo = flet_root.parent
    src = repo / "darkness_dungeon-master" / "darkness_dungeon-master" / "assets"
    dst = flet_root / "assets"
    if not src.is_dir():
        print(f"Source not found (skipping): {src}")
        return 0
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, dirs_exist_ok=True)
    print(f"Synced assets:\n  {src}\n  -> {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
