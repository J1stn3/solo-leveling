"""HUD: stats card (top-left), control hint strip (bottom). Uses refs for flicker-free updates."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import flet as ft

import constants as C
from models.app_model import AppModel
from models.game_model import GameModel

# Match main menu Solo Leveling palette
_BORDER = "#2a4a6a"
_PANEL = "#0c111c"
_ACCENT = "#4ae8ff"
_MUTED = "#8b9cb8"
_TRACK = "#1a2434"
_HP_FILL = "#2ee59a"
_STA_FILL = "#f0c14d"
_KEY_ACTIVE = "#ffd54f"
_POT_ACTIVE = "#ff7eb3"


_BAR_W = 172.0


@dataclass
class HudRefs:
    """Mutable HUD widgets — update in place instead of rebuilding the tree each tick."""

    life: ft.Ref[ft.Container] = field(default_factory=ft.Ref)
    stamina: ft.Ref[ft.Container] = field(default_factory=ft.Ref)
    tier_cur: ft.Ref[ft.Text] = field(default_factory=ft.Ref)
    pause_badge: ft.Ref[ft.Container] = field(default_factory=ft.Ref)
    key_count: ft.Ref[ft.Text] = field(default_factory=ft.Ref)
    pot_count: ft.Ref[ft.Text] = field(default_factory=ft.Ref)
    key_icon: ft.Ref[ft.Icon] = field(default_factory=ft.Ref)
    pot_icon: ft.Ref[ft.Icon] = field(default_factory=ft.Ref)
    hint: ft.Ref[ft.Text] = field(default_factory=ft.Ref)
    objective: ft.Ref[ft.Text] = field(default_factory=ft.Ref)


def game_objective_hint(game: GameModel, tr: Callable[[str], str]) -> str:
    """Short goal line for the HUD so the player knows how to reach victory."""
    if game.game_over:
        return tr("hud_objective_over")
    if not game.wizard_done:
        return tr("hud_objective_wizard")
    if any(e.kind == "boss" and not e.dead for e in game.enemies):
        return tr("hud_objective_boss")
    if not game.kid_done:
        return tr("hud_objective_rescue")
    return tr("hud_objective_cleared")


def _stat_bar(
    *,
    ref: ft.Ref[ft.Container],
    value: float,
    fill: str,
    width: float = _BAR_W,
) -> ft.Container:
    """Pixel-width fill bar (avoids ``ProgressBar`` repaint flicker on some Windows Flet builds)."""
    fw = max(0.0, min(width, width * value))
    return ft.Container(
        width=width,
        height=10,
        bgcolor=_TRACK,
        border_radius=6,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Row(
            [
                ft.Container(
                    ref=ref,
                    width=fw,
                    height=8,
                    bgcolor=fill,
                    border_radius=4,
                    margin=ft.margin.symmetric(vertical=1),
                ),
                ft.Container(expand=True, height=1),
            ],
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def _inventory_chip(
    *,
    count_ref: ft.Ref[ft.Text],
    icon: ft.Icon,
    count: int,
    active_color: str,
) -> ft.Container:
    return ft.Container(
        padding=ft.padding.symmetric(horizontal=10, vertical=6),
        bgcolor="#0a1018",
        border=ft.Border.all(1, _BORDER),
        border_radius=8,
        content=ft.Row(
            [
                icon,
                ft.Text(
                    ref=count_ref,
                    value=f"×{count}",
                    size=12,
                    weight=ft.FontWeight.W_600,
                    color=active_color if count > 0 else "#4a5568",
                ),
            ],
            spacing=6,
            tight=True,
        ),
    )


def build_hud(
    app: AppModel,
    game: GameModel | None,
    refs: HudRefs | None = None,
    *,
    tr: Callable[[str], str] | None = None,
) -> ft.Container:
    """Full-screen overlay: stats top-left, hint bar bottom; does not block mouse to canvas."""
    if not game:
        return ft.Container(expand=True)
    if refs is None:
        refs = HudRefs()

    p = game.player
    life_v = p.life / max(1.0, p.max_life)
    stam_v = p.stamina / 100.0
    key_n = int(p.inventory.get(C.ITEM_KEY, 0))
    pot_n = int(p.inventory.get(C.ITEM_POTION, 0))

    tier_cur = game.dungeon_level + 1
    tier_max = C.MAX_DUNGEON_LEVELS

    life_bar = _stat_bar(ref=refs.life, value=life_v, fill=_HP_FILL)
    stam_bar = _stat_bar(ref=refs.stamina, value=stam_v, fill=_STA_FILL)

    objective_text = ""
    if tr is not None:
        objective_text = game_objective_hint(game, tr)

    def _bar_row(label: str, bar: ft.Container) -> ft.Row:
        return ft.Row(
            [
                ft.Container(
                    width=36,
                    alignment=ft.Alignment.CENTER_RIGHT,
                    content=ft.Text(
                        label,
                        size=10,
                        weight=ft.FontWeight.W_800,
                        color=_MUTED,
                        text_align=ft.TextAlign.RIGHT,
                    ),
                ),
                bar,
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    key_icon = ft.Icon(
        ft.Icons.KEY,
        ref=refs.key_icon,
        size=18,
        color=_KEY_ACTIVE if key_n > 0 else "#4a5568",
    )
    pot_icon = ft.Icon(
        ft.Icons.LOCAL_DRINK,
        ref=refs.pot_icon,
        size=18,
        color=_POT_ACTIVE if pot_n > 0 else "#4a5568",
    )

    pause_badge = ft.Container(
        ref=refs.pause_badge,
        visible=game.paused,
        padding=ft.padding.symmetric(horizontal=10, vertical=4),
        bgcolor="#5c1010cc",
        border=ft.Border.all(1, "#ff6b6b"),
        border_radius=6,
        content=ft.Text(
            "PAUSED",
            size=11,
            weight=ft.FontWeight.W_800,
            color="#ffb4b4",
        ),
    )

    stats_card = ft.Container(
        padding=ft.padding.all(14),
        bgcolor=_PANEL,
        border=ft.Border.all(1, _BORDER),
        border_radius=14,
        shadow=ft.BoxShadow(
            blur_radius=20,
            spread_radius=0,
            color="#00000088",
            offset=ft.Offset(0, 6),
        ),
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.FLAG, size=14, color=_ACCENT),
                        ft.Container(width=6),
                        ft.Text(
                            ref=refs.objective,
                            value=objective_text,
                            size=11,
                            weight=ft.FontWeight.W_700,
                            color=_ACCENT,
                            expand=True,
                            max_lines=3,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    tight=True,
                ),
                ft.Container(height=8),
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    "DUNGEON",
                                    size=9,
                                    weight=ft.FontWeight.W_600,
                                    color=_MUTED,
                                    style=ft.TextStyle(letter_spacing=2),
                                ),
                                ft.Row(
                                    [
                                        ft.Text(
                                            ref=refs.tier_cur,
                                            value=str(tier_cur),
                                            size=22,
                                            weight=ft.FontWeight.W_800,
                                            color=_ACCENT,
                                        ),
                                        ft.Text(
                                            f"  /  {tier_max}",
                                            size=14,
                                            weight=ft.FontWeight.W_500,
                                            color=_MUTED,
                                        ),
                                    ],
                                    spacing=0,
                                    tight=True,
                                ),
                            ],
                            spacing=2,
                            tight=True,
                            expand=True,
                        ),
                        pause_badge,
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Container(height=10),
                _bar_row("HP", life_bar),
                ft.Container(height=6),
                _bar_row("STA", stam_bar),
                ft.Container(height=10),
                ft.Row(
                    [
                        _inventory_chip(
                            count_ref=refs.key_count,
                            icon=key_icon,
                            count=key_n,
                            active_color=_KEY_ACTIVE,
                        ),
                        _inventory_chip(
                            count_ref=refs.pot_count,
                            icon=pot_icon,
                            count=pot_n,
                            active_color=_POT_ACTIVE,
                        ),
                    ],
                    spacing=10,
                ),
            ],
            tight=True,
        ),
    )

    hint_strip = ft.Container(
        padding=ft.padding.symmetric(horizontal=16, vertical=10),
        bgcolor="#070a12",
        border=ft.Border(
            top=ft.BorderSide(1, _BORDER),
            left=ft.BorderSide(1, _BORDER),
            right=ft.BorderSide(1, _BORDER),
        ),
        border_radius=ft.BorderRadius.only(top_left=12, top_right=12),
        content=ft.Row(
            [
                ft.Icon(ft.Icons.GAMEPAD_OUTLINED, size=16, color=_ACCENT),
                ft.Container(width=8),
                ft.Text(
                    ref=refs.hint,
                    value=app.hud_status,
                    size=11,
                    color="#b8c4d9",
                    expand=True,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    return ft.Container(
        expand=True,
        ignore_interactions=True,
        content=ft.Stack(
            expand=True,
            controls=[
                ft.Container(stats_card, left=12, top=12),
                ft.Container(
                    hint_strip,
                    left=12,
                    right=12,
                    bottom=10,
                ),
            ],
        ),
    )


def _append_dirty(out: list[ft.Control], ctrl: ft.Control | None) -> None:
    if ctrl is not None and ctrl not in out:
        out.append(ctrl)


def sync_hud(app: AppModel, game: GameModel, refs: HudRefs, tr: Callable[[str], str]) -> list[ft.Control]:
    """Apply latest game/app state to ref-backed controls. Returns controls to pass to ``page.update``."""
    dirty: list[ft.Control] = []
    p = game.player

    goal = game_objective_hint(game, tr)
    ot = refs.objective.current
    if ot is not None and ot.value != goal:
        ot.value = goal
        _append_dirty(dirty, ot)

    life_v = p.life / max(1.0, p.max_life)
    lb = refs.life.current
    if lb is not None:
        target = max(0.0, min(_BAR_W, _BAR_W * life_v))
        cur = float(lb.width or 0.0)
        if abs(cur - target) > 0.75:
            lb.width = target
            _append_dirty(dirty, lb)

    stam_v = p.stamina / 100.0
    sb = refs.stamina.current
    if sb is not None:
        target_s = max(0.0, min(_BAR_W, _BAR_W * stam_v))
        cur_s = float(sb.width or 0.0)
        if abs(cur_s - target_s) > 0.75:
            sb.width = target_s
            _append_dirty(dirty, sb)

    tier_s = str(game.dungeon_level + 1)
    tt = refs.tier_cur.current
    if tt is not None and tt.value != tier_s:
        tt.value = tier_s
        _append_dirty(dirty, tt)

    pb = refs.pause_badge.current
    if pb is not None and pb.visible != game.paused:
        pb.visible = game.paused
        _append_dirty(dirty, pb)

    key_n = int(p.inventory.get(C.ITEM_KEY, 0))
    pot_n = int(p.inventory.get(C.ITEM_POTION, 0))

    kc = refs.key_count.current
    if kc is not None:
        new_k = f"×{key_n}"
        if kc.value != new_k:
            kc.value = new_k
            kc.color = _KEY_ACTIVE if key_n > 0 else "#4a5568"
            _append_dirty(dirty, kc)

    pc = refs.pot_count.current
    if pc is not None:
        new_p = f"×{pot_n}"
        if pc.value != new_p:
            pc.value = new_p
            pc.color = _POT_ACTIVE if pot_n > 0 else "#4a5568"
            _append_dirty(dirty, pc)

    ki = refs.key_icon.current
    if ki is not None:
        nc = _KEY_ACTIVE if key_n > 0 else "#4a5568"
        if ki.color != nc:
            ki.color = nc
            _append_dirty(dirty, ki)

    pi = refs.pot_icon.current
    if pi is not None:
        npc = _POT_ACTIVE if pot_n > 0 else "#4a5568"
        if pi.color != npc:
            pi.color = npc
            _append_dirty(dirty, pi)

    ht = refs.hint.current
    if ht is not None and ht.value != app.hud_status:
        ht.value = app.hud_status
        _append_dirty(dirty, ht)

    return dirty
