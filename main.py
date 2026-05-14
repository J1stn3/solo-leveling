"""
Application entry: Flet page and MVC shell (`views.main_view.setup_application`).
"""

from __future__ import annotations

import sys
from pathlib import Path

import flet as ft

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from views.main_view import setup_application  # noqa: E402


def main(page: ft.Page) -> None:
    setup_application(page)


if __name__ == "__main__":
    ft.run(main)
