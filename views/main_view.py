"""Application shell: wires Flet routing, menu vs game views, and `AppController`."""

from __future__ import annotations

import sys
from pathlib import Path

import flet as ft

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import constants as C  # noqa: E402
from controllers.app_controller import AppController  # noqa: E402
from views.game_view import build_game_view  # noqa: E402
from views.menu_view import build_menu_view  # noqa: E402


def setup_application(page: ft.Page) -> AppController:
    """Configure page chrome, create controller, and attach route-driven view sync."""
    page.title = C.APP_DISPLAY_NAME
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = ft.Colors.BLACK
    page.padding = 0

    ctrl = AppController(page)

    def sync_views() -> None:
        page.views.clear()
        if ctrl.game_model is not None and ctrl.world_bundle is not None:
            page.views.append(build_game_view(ctrl, ctrl.world_bundle))
        else:
            page.views.append(build_menu_view(ctrl))

    def on_route_change(_: ft.RouteChangeEvent) -> None:
        sync_views()
        page.update()

    page.on_route_change = on_route_change

    def route() -> None:
        sync_views()
        page.update()
        if ctrl.game_model is not None and ctrl.world_bundle is not None:
            page.go("/game")
        else:
            page.go("/")

    ctrl.set_route_callback(route)
    route()
    return ctrl
