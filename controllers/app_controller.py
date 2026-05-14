"""
Application controller: owns models, services, dispatcher; bridges Flet views.
All user/game actions should be submitted as `Request` objects to `dispatch()`.
"""

from __future__ import annotations

from typing import Callable

from models.app_model import AppModel
from models.game_model import GameModel
from requests.request_dispatcher import RequestDispatcher
from services.audio_service import AudioService
from services.game_play_service import GamePlayService
from services.game_world_service import load_tiled_bundle
from services.launch_service import LaunchService
from services.localization_service import LocalizationService


class AppController:
    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.app_model = AppModel()
        self.game_model: GameModel | None = None
        self.world_bundle: dict | None = None

        self.localization = LocalizationService()
        self.localization.load(self.app_model.locale)
        self.audio = AudioService()
        self.audio.preload()
        self.launch = LaunchService()
        self.game_play = GamePlayService(self.audio)

        self.dispatcher = RequestDispatcher(self)
        self._on_route_change: Callable[[], None] | None = None

    def dispatch(self, request) -> None:
        self.dispatcher.dispatch(request)

    def set_locale(self, locale: str) -> None:
        self.app_model.locale = locale
        self.localization.load(locale)

    def set_route_callback(self, cb: Callable[[], None]) -> None:
        self._on_route_change = cb

    def enter_game(self) -> None:
        self.audio.stop_bgm()
        self.world_bundle = load_tiled_bundle()
        self.game_model = GameModel()
        assert self.world_bundle is not None
        self.game_model.reset_from_map(
            self.world_bundle["collision"],
            self.world_bundle["objects"],
        )
        self.audio.play_bgm("explore")
        if self._on_route_change:
            self._on_route_change()

    def enter_menu(self) -> None:
        self.audio.stop_bgm()
        self.game_model = None
        self.world_bundle = None
        if self._on_route_change:
            self._on_route_change()

    def restart_game_session(self) -> None:
        if not self.world_bundle or not self.game_model:
            return
        self.game_model.dungeon_level = 0
        self.game_model.reset_from_map(
            self.world_bundle["collision"],
            self.world_bundle["objects"],
        )
        self.audio.play_bgm("explore")

    def advance_dungeon_level(self) -> None:
        if not self.world_bundle or not self.game_model:
            return
        self.game_model.dungeon_level += 1
        self.game_model.reset_from_map(
            self.world_bundle["collision"],
            self.world_bundle["objects"],
        )
        self.audio.play_bgm("explore")

    def tick_game(self, dt: float) -> None:
        if self.game_model:
            self.game_play.tick(self.game_model, dt)

    def finish_dialog(self, kind: str | None) -> None:
        if not self.game_model:
            return
        g = self.game_model
        g.pending_dialog = None
        g.dialog_kind = None
        if kind == "boss":
            self.game_play.on_boss_dialog_finished(g)
        elif kind == "wizard":
            self.game_play.on_wizard_dialog_finished(g)
        elif kind == "kid":
            self.game_play.on_kid_dialog_finished(g)
        # "door" and None: nothing else to run
