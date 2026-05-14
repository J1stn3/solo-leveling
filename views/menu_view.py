"""Main menu view (title, play, settings, locale, keyboard tip)."""

from __future__ import annotations

from pathlib import Path

import flet as ft

import constants as C
from controllers.app_controller import AppController
from requests.app_requests import (
    SetLocaleRequest,
    ShowSettingsRequest,
    StartGameRequest,
)
from services.game_world_service import resolve_asset

# Solo Leveling–inspired palette: cold blues, cyan gate accent, deep void base.
_BG_TOP = "#0f1624"
_BG_MID = "#080c14"
_BG_BOTTOM = "#030508"
_PANEL = "#0c111c"
_PANEL_BORDER = "#2a4a6a"
_ACCENT = "#4ae8ff"
_ACCENT_DIM = "#2a8a9e"
_MUTED = "#8b9cb8"
_TAGLINE = "#5c6d88"


def _controls_section(*, tip_path: Path | None, frame_inner_width: int) -> ft.Column:
    img_w = max(200, frame_inner_width - 32)
    if tip_path is not None and tip_path.is_file():
        tip_block = ft.Container(
            padding=ft.padding.all(14),
            border=ft.Border.all(1, _PANEL_BORDER),
            border_radius=14,
            bgcolor="#060910",
            gradient=ft.LinearGradient(
                begin=ft.Alignment.TOP_CENTER,
                end=ft.Alignment.BOTTOM_CENTER,
                colors=["#0f1a28", "#060910"],
            ),
            content=ft.Column(
                [
                    ft.Image(
                        src=str(tip_path),
                        width=img_w,
                        height=100,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                tight=True,
            ),
        )
    else:
        tip_block = ft.Container(height=0)

    return ft.Column(
        [
            ft.Row(
                [
                    ft.Container(
                        width=3,
                        height=16,
                        bgcolor=_ACCENT,
                        border_radius=2,
                    ),
                    ft.Icon(ft.Icons.KEYBOARD_COMMAND_KEY, size=16, color=_ACCENT_DIM),
                    ft.Text(
                        "CONTROLS",
                        size=11,
                        weight=ft.FontWeight.W_700,
                        color=_MUTED,
                        style=ft.TextStyle(letter_spacing=4),
                    ),
                    ft.Container(
                        width=3,
                        height=16,
                        bgcolor=_ACCENT,
                        border_radius=2,
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=10,
            ),
            ft.Container(height=10),
            tip_block,
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        tight=True,
    )


def build_menu_view(ctrl: AppController) -> ft.View:
    cs = ft.ControlState

    loc = ft.Dropdown(
        label="Language",
        width=200,
        value=ctrl.app_model.locale,
        options=[ft.dropdown.Option("en"), ft.dropdown.Option("pt")],
        border_color=_PANEL_BORDER,
        focused_border_color=_ACCENT,
        bgcolor="#0a0e18",
        color=ft.Colors.WHITE,
        label_style=ft.TextStyle(color=_MUTED),
        on_select=lambda e: ctrl.dispatch(SetLocaleRequest(locale=str(e.control.value))),
    )

    tip_path = resolve_asset("images", "keyboard_tip.png")
    tip_file = tip_path if tip_path.is_file() else None

    def on_settings(_):
        ctrl.dispatch(ShowSettingsRequest())
        dlg = ft.AlertDialog(
            modal=True,
            bgcolor=_PANEL,
            shape=ft.RoundedRectangleBorder(radius=16),
            title=ft.Row(
                [
                    ft.Icon(ft.Icons.TUNE, color=_ACCENT, size=22),
                    ft.Text("Settings", size=20, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
                ],
                spacing=10,
            ),
            content=ft.Column(
                [
                    loc,
                    ft.Container(height=16),
                    _controls_section(tip_path=tip_file, frame_inner_width=300),
                ],
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                width=340,
            ),
            actions=[
                ft.TextButton(
                    "Close",
                    style=ft.ButtonStyle(color=_ACCENT),
                    on_click=lambda _: ctrl.page.pop_dialog(),
                )
            ],
        )
        ctrl.page.open(dlg)

    title_words = C.APP_DISPLAY_NAME.strip().split(None, 1)
    if len(title_words) >= 2:
        first, rest = title_words[0], title_words[1]
        title_row = ft.Text(
            spans=[
                ft.TextSpan(
                    f"{first} ",
                    ft.TextStyle(
                        size=40,
                        weight=ft.FontWeight.W_200,
                        color=ft.Colors.WHITE,
                        letter_spacing=4,
                    ),
                ),
                ft.TextSpan(
                    rest.upper(),
                    ft.TextStyle(
                        size=40,
                        weight=ft.FontWeight.W_800,
                        color=_ACCENT,
                        letter_spacing=6,
                    ),
                ),
            ],
            text_align=ft.TextAlign.CENTER,
        )
    else:
        title_row = ft.Text(
            C.APP_DISPLAY_NAME,
            size=40,
            weight=ft.FontWeight.W_700,
            color=_ACCENT,
            text_align=ft.TextAlign.CENTER,
        )

    play_label = ctrl.localization.tr("play_cap")
    play_btn = ft.ElevatedButton(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.PLAY_CIRCLE_FILL, color=ft.Colors.WHITE, size=26),
                ft.Text(play_label, size=16, weight=ft.FontWeight.W_600),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10,
        ),
        width=280,
        style=ft.ButtonStyle(
            bgcolor={cs.DEFAULT: _ACCENT_DIM, cs.HOVERED: "#32b8d0"},
            color={cs.DEFAULT: ft.Colors.WHITE},
            padding=ft.padding.symmetric(horizontal=20, vertical=18),
            shape=ft.RoundedRectangleBorder(radius=12),
            elevation={cs.DEFAULT: 6, cs.HOVERED: 12},
            shadow_color={cs.DEFAULT: "#00334488"},
        ),
        on_click=lambda _: ctrl.dispatch(StartGameRequest()),
    )

    settings_btn = ft.OutlinedButton(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.SETTINGS_OUTLINED, color=_ACCENT, size=20),
                ft.Text("Settings", size=15, weight=ft.FontWeight.W_500, color=ft.Colors.WHITE),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8,
        ),
        width=280,
        style=ft.ButtonStyle(
            bgcolor={cs.DEFAULT: ft.Colors.TRANSPARENT, cs.HOVERED: "#152535"},
            side=ft.BorderSide(1.5, _PANEL_BORDER),
            overlay_color="#1a3a4888",
            padding=ft.padding.symmetric(horizontal=20, vertical=14),
            shape=ft.RoundedRectangleBorder(radius=12),
        ),
        on_click=on_settings,
    )

    panel_width = 480
    controls_col = _controls_section(tip_path=tip_file, frame_inner_width=panel_width - 56)

    panel = ft.Container(
        width=panel_width,
        padding=ft.padding.symmetric(horizontal=28, vertical=36),
        bgcolor=_PANEL,
        border=ft.Border.all(1, _PANEL_BORDER),
        border_radius=24,
        shadow=ft.BoxShadow(
            blur_radius=56,
            spread_radius=0,
            color="#000a1a99",
            offset=ft.Offset(0, 24),
        ),
        content=ft.Column(
            [
                title_row,
                ft.Container(height=8),
                ft.Text(
                    "Descend alone. Survive. Grow stronger.",
                    size=13,
                    color=_TAGLINE,
                    italic=True,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Container(height=6),
                ft.Container(
                    width=180,
                    height=3,
                    border_radius=2,
                    gradient=ft.LinearGradient(
                        colors=["transparent", _ACCENT, "transparent"],
                        stops=[0, 0.5, 1],
                    ),
                ),
                ft.Container(height=26),
                play_btn,
                ft.Container(height=12),
                settings_btn,
                ft.Container(height=28),
                ft.Container(
                    height=1,
                    margin=ft.margin.symmetric(horizontal=24),
                    bgcolor="#1e2a3d",
                ),
                ft.Container(height=22),
                controls_col,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            tight=True,
        ),
    )

    return ft.View(
        route="/",
        bgcolor=_BG_BOTTOM,
        padding=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.Stack(
                expand=True,
                controls=[
                    ft.Container(
                        expand=True,
                        gradient=ft.LinearGradient(
                            begin=ft.Alignment.TOP_CENTER,
                            end=ft.Alignment.BOTTOM_CENTER,
                            colors=[_BG_TOP, _BG_MID, _BG_BOTTOM],
                            stops=[0.0, 0.45, 1.0],
                        ),
                    ),
                    ft.Container(
                        expand=True,
                        gradient=ft.RadialGradient(
                            colors=["#2a6cff22", "#0a204030", "transparent"],
                            stops=[0.0, 0.35, 1.0],
                            center=ft.Alignment(0, -0.88),
                            radius=1.35,
                        ),
                    ),
                    ft.Container(
                        expand=True,
                        alignment=ft.Alignment.CENTER,
                        content=panel,
                    ),
                ],
            )
        ],
    )
