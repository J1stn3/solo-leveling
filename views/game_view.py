"""
In-game view: full-frame ``ft.Image`` (PNG bytes) + Stack HUD; repaint one shell for stable compositing.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any

import flet as ft

import constants as C
from controllers.app_controller import AppController
from requests.app_requests import ReturnToMenuRequest
from requests.game_requests import (
    MeleeAttackRequest,
    MovePlayerRequest,
    NextDungeonRequest,
    PauseGameRequest,
    RangedAttackRequest,
    RestartGameRequest,
    ResumeGameRequest,
    TickRequest,
    UsePotionRequest,
)
from services.desktop_click_poll import _ClickPollState, poll_windows_clicks, reset_click_poll
from services.game_frame_render import blank_frame_png, render_game_frame_png
from services.game_world_service import resolve_asset
from views.hud_view import HudRefs, build_hud, sync_hud


def _canon_keyboard_key(raw: str) -> str | None:
    """Map platform key labels onto the names used by the game loop (`keys_down`)."""
    if not raw:
        return None
    t = raw.strip().lower()
    c = t.replace(" ", "")
    if c in ("arrowleft",):
        return "arrow left"
    if c in ("arrowright",):
        return "arrow right"
    if c in ("arrowup",):
        return "arrow up"
    if c in ("arrowdown",):
        return "arrow down"
    if t in (" ", "space"):
        return "space"
    if len(t) == 1:
        return t
    return t


def build_game_view(ctrl: AppController, world: dict) -> ft.View:
    assert ctrl.game_model is not None
    game = ctrl.game_model
    hud_host = ft.Ref[ft.Container]()
    game_shell = ft.Ref[ft.Container]()
    vw, vh = ctrl.page.window.width or 960, ctrl.page.window.height or 540
    init_w = max(320, int(vw))
    init_h = max(240, int(vh))
    _blank_png = blank_frame_png(init_w, init_h)
    # ``cv.Canvas`` / ``cv.Image`` often flicker on Windows; ``ft.Image`` + ``gapless_playback``
    # holds the previous texture until the new PNG decodes. Fixed width/height match the render buffer.
    _frame_img = ft.Image(
        src=_blank_png,
        width=float(init_w),
        height=float(init_h),
        fit=ft.BoxFit.FILL,
        gapless_playback=True,
        filter_quality=ft.FilterQuality.NONE,
    )
    playfield = ft.Container(expand=True, bgcolor="#212121", content=_frame_img)
    keys_down: set[str] = set()
    game_task: dict[str, asyncio.Task | None] = {"t": None}
    pause_overlay = ft.Ref[ft.Container]()
    hud_refs = HudRefs()
    _last_frame_png: dict[str, bytes | None] = {"b": None}
    # Flet hit-testing over Canvas is unreliable on Windows desktop; poll native buttons instead.
    use_native_mouse = sys.platform == "win32" and not bool(ctrl.page.web)
    win_click = _ClickPollState()

    hud_last_struct: dict[str, Any] = {"dungeon": game.dungeon_level}

    def rebuild_hud():
        box = hud_host.current
        if box:
            box.content = build_hud(ctrl.app_model, ctrl.game_model, hud_refs, tr=ctrl.localization.tr)

    def _skip_all_story_dialog() -> None:
        """Clear in-world story queues without ``AlertDialog`` popups (gameplay callbacks still run)."""
        if not (game.dialog_queue or game.pending_dialog):
            return
        kind = game.dialog_kind
        game.dialog_queue.clear()
        ctrl.finish_dialog(kind)

    def stop_loop():
        t = game_task.get("t")
        if t and not t.done():
            t.cancel()
        game_task["t"] = None
        try:
            ctrl.audio.stop_bgm()
        except RuntimeError:
            pass
        reset_click_poll(win_click)
        _last_frame_png["b"] = None

    def _session_alive() -> bool:
        try:
            _ = ctrl.page.session
            return True
        except RuntimeError:
            return False

    async def game_loop():
        # Let route() finish appending this View and run page.update() before drawing.
        await asyncio.sleep(0)
        dt = 1.0 / C.GAME_LOOP_HZ
        tileset = Path(world["tileset_png"])
        render_tick = 0
        while ctrl.game_model is game and _session_alive():
            render_tick += 1
            if game.needs_ui_talk:
                game.needs_ui_talk = False
                _skip_all_story_dialog()
            if not game.in_dialog() and not game.paused:
                ix = iy = 0.0
                if "arrow left" in keys_down or "a" in keys_down:
                    ix -= 1
                if "arrow right" in keys_down or "d" in keys_down:
                    ix += 1
                if "arrow up" in keys_down or "w" in keys_down:
                    iy -= 1
                if "arrow down" in keys_down or "s" in keys_down:
                    iy += 1
                ctrl.dispatch(MovePlayerRequest(ix=ix, iy=iy, dt=dt))
                if "z" in keys_down:
                    ctrl.dispatch(RangedAttackRequest())
            ctrl.dispatch(TickRequest(dt=dt))
            if use_native_mouse:
                title = (ctrl.page.title or "").strip() or C.APP_DISPLAY_NAME
                lc, rc = poll_windows_clicks(title, win_click)
                if not game.in_dialog() and not game.paused and not game.game_over:
                    if lc:
                        ctrl.dispatch(MeleeAttackRequest())
                    if rc:
                        ctrl.dispatch(RangedAttackRequest())
            if game.game_over:
                ctrl.audio.stop_bgm()
                go = resolve_asset("images", "game_over.png")
                if not go.is_file():
                    go = resolve_asset("game_over.png")
                content = ft.Image(src=str(go), height=100) if go.is_file() else ft.Text("Game Over")
                try:
                    ctrl.page.show_dialog(
                        ft.AlertDialog(
                            title=ft.Text("Game Over"),
                            content=content,
                            actions=[
                                ft.TextButton(
                                    ctrl.localization.tr("play_again_cap"),
                                    on_click=lambda _: (
                                        ctrl.page.pop_dialog(),
                                        ctrl.dispatch(RestartGameRequest()),
                                        start(),
                                    ),
                                ),
                                ft.TextButton(
                                    "Menu",
                                    on_click=lambda _: (
                                        ctrl.page.pop_dialog(),
                                        stop_loop(),
                                        ctrl.dispatch(ReturnToMenuRequest()),
                                    ),
                                ),
                            ],
                        )
                    )
                except RuntimeError:
                    pass
                break
            if game.victory_pending:
                game.victory_pending = False
                game.paused = True
                ctrl.audio.stop_bgm()
                ctrl.audio.route_event("victory")

                def to_menu(_=None):
                    ctrl.page.pop_dialog()
                    game.paused = False
                    stop_loop()
                    ctrl.dispatch(ReturnToMenuRequest())

                def on_next_dungeon(_=None):
                    ctrl.page.pop_dialog()
                    game.paused = False
                    ctrl.dispatch(NextDungeonRequest())

                body_lines = [
                    ctrl.localization.tr("thanks"),
                    "",
                    ctrl.localization.tr("victory_next_hint"),
                ]
                dlg = ft.AlertDialog(
                    title=ft.Text(ctrl.localization.tr("congratulations")),
                    content=ft.Text("\n".join(body_lines), width=420),
                    actions=[],
                )
                if game.victory_has_next_dungeon:
                    dlg.actions = [
                        ft.TextButton(
                            ctrl.localization.tr("continue_next_dungeon"),
                            on_click=lambda _: on_next_dungeon(),
                        ),
                        ft.TextButton(ctrl.localization.tr("menu_cap"), on_click=to_menu),
                    ]
                else:
                    dlg.actions = [ft.TextButton(ctrl.localization.tr("menu_cap"), on_click=to_menu)]
                try:
                    ctrl.page.show_dialog(dlg)
                except RuntimeError:
                    pass
            try:
                patch: list[ft.Control] = []
                stride = max(1, int(C.GAME_RENDER_STRIDE))
                if render_tick % stride == 0:
                    ww = max(320, int(ctrl.page.window.width or vw))
                    hh = max(240, int(ctrl.page.window.height or vh))
                    aw, ah = float(ww), float(hh)
                    fw = float(_frame_img.width or 0)
                    fh = float(_frame_img.height or 0)
                    size_changed = abs(fw - aw) > 0.5 or abs(fh - ah) > 0.5
                    if size_changed:
                        _frame_img.width, _frame_img.height = aw, ah
                    png = render_game_frame_png(game, world, tileset, ww, hh)
                    prev = _last_frame_png["b"]
                    same_png = prev is not None and prev == png
                    if not same_png:
                        _last_frame_png["b"] = png
                        _frame_img.src = png
                    if not same_png or size_changed:
                        patch.append(_frame_img)

                hud_dirty: list[ft.Control] = []
                if hud_last_struct["dungeon"] != game.dungeon_level:
                    hud_last_struct["dungeon"] = game.dungeon_level
                    rebuild_hud()
                    hb = hud_host.current
                    if hb:
                        hud_dirty.append(hb)
                else:
                    hud_dirty.extend(sync_hud(ctrl.app_model, game, hud_refs, ctrl.localization.tr))

                po = pause_overlay.current
                if po and po.visible != game.paused:
                    po.visible = game.paused
                    patch.append(po)

                # Repaint one ancestor of canvas + HUD so Flutter composites one layer. Avoids both
                # partial-update holes and full ``page.update()`` flashing the whole window chrome.
                to_update: list[ft.Control] = [*patch, *hud_dirty]
                if to_update:
                    hb = hud_host.current
                    if hb is not None and hb not in to_update:
                        to_update.append(hb)
                    shell = game_shell.current
                    if shell is not None:
                        ctrl.page.update(shell, *to_update)
                    else:
                        ctrl.page.update(*to_update)
            except RuntimeError:
                break
            await asyncio.sleep(dt)

    def start():
        stop_loop()
        game_task["t"] = ctrl.page.run_task(game_loop)

    def on_kl_down(e: ft.KeyDownEvent):
        n = _canon_keyboard_key(e.key)
        if n:
            keys_down.add(n)
        if not n:
            return
        if n == "space":
            if game.in_dialog():
                _skip_all_story_dialog()
            else:
                ctrl.dispatch(MeleeAttackRequest())
        elif n == "q":
            if not game.in_dialog() and not game.paused:
                ctrl.dispatch(UsePotionRequest())
        elif n == "escape":
            ctrl.dispatch(PauseGameRequest(paused=not game.paused))

    def on_kl_up(e: ft.KeyUpEvent):
        k = _canon_keyboard_key(e.key)
        if k:
            keys_down.discard(k)

    def on_playfield_primary(_: ft.ControlEvent):
        if game.in_dialog() or game.paused or game.game_over:
            return
        ctrl.dispatch(MeleeAttackRequest())

    def on_playfield_secondary(_: ft.ControlEvent):
        if game.in_dialog() or game.paused or game.game_over:
            return
        ctrl.dispatch(RangedAttackRequest())

    # Web / non-Windows: keep a full-screen hit layer (best effort). Windows desktop uses native poll instead.
    hit_overlay = ft.GestureDetector(
        expand=True,
        mouse_cursor=ft.MouseCursor.CLICK,
        content=ft.Container(expand=True, bgcolor=ft.Colors.TRANSPARENT),
        on_tap=on_playfield_primary,
        on_secondary_tap=on_playfield_secondary,
    )

    def resume_pause(_):
        ctrl.dispatch(ResumeGameRequest())

    def leave_game(_):
        ctrl.dispatch(ResumeGameRequest())
        stop_loop()
        ctrl.dispatch(ReturnToMenuRequest())

    pause_body = ft.Container(
        ref=pause_overlay,
        visible=game.paused,
        expand=True,
        bgcolor="#99000000",
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            [
                ft.Text("Paused", size=24, color=ft.Colors.WHITE),
                ft.ElevatedButton("Resume", on_click=resume_pause),
                ft.ElevatedButton("Return to menu", on_click=leave_game),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    hud_box = ft.Container(
        ref=hud_host,
        content=build_hud(ctrl.app_model, game, hud_refs, tr=ctrl.localization.tr),
    )

    ctrl.app_model.hud_status = ctrl.localization.tr("hud_controls_hint")

    stack_layers: list[ft.Control] = [playfield]
    if not use_native_mouse:
        stack_layers.append(hit_overlay)
    stack_layers.extend(
        [
            pause_body,
            ft.Container(hud_box, left=0, top=0, right=0, bottom=0),
        ]
    )
    main_stack = ft.Stack(
        stack_layers,
        expand=True,
        fit=ft.StackFit.EXPAND,
        alignment=ft.Alignment.TOP_LEFT,
        clip_behavior=ft.ClipBehavior.NONE,
    )
    keyboard_layer = ft.KeyboardListener(
        content=main_stack,
        expand=True,
        autofocus=True,
        on_key_down=on_kl_down,
        on_key_up=on_kl_up,
    )
    shell = ft.Container(ref=game_shell, expand=True, content=keyboard_layer)

    def _on_page_window_close(_):
        stop_loop()

    ctrl.page.on_close = _on_page_window_close

    start()

    return ft.View(
        route="/game",
        bgcolor=ft.Colors.BLACK,
        padding=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[shell],
    )
