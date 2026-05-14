"""Maps request types to controller handlers (dispatcher pattern)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from requests.app_requests import (
    OpenUrlRequest,
    ReturnToMenuRequest,
    SetJoystickModeRequest,
    SetLocaleRequest,
    ShowSettingsRequest,
    StartGameRequest,
)
from requests.base import Request, Response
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

if TYPE_CHECKING:
    from controllers.app_controller import AppController


class RequestDispatcher:
    """Single entry for routing requests to controller/service logic."""

    def __init__(self, controller: AppController) -> None:
        self._c = controller
        self._handlers: dict[type, Callable[[Request], Response]] = {
            SetLocaleRequest: self._h_set_locale,
            SetJoystickModeRequest: self._h_set_joy,
            OpenUrlRequest: self._h_url,
            StartGameRequest: self._h_start_game,
            ReturnToMenuRequest: self._h_return_menu,
            ShowSettingsRequest: self._h_settings,
            TickRequest: self._h_tick,
            MovePlayerRequest: self._h_move,
            MeleeAttackRequest: self._h_melee,
            RangedAttackRequest: self._h_ranged,
            PauseGameRequest: self._h_pause,
            ResumeGameRequest: self._h_resume,
            RestartGameRequest: self._h_restart,
            UsePotionRequest: self._h_use_potion,
            NextDungeonRequest: self._h_next_dungeon,
        }

    def dispatch(self, request: Request) -> Response:
        handler = self._handlers.get(type(request))
        if not handler:
            return Response(False, f"No handler for {type(request).__name__}")
        return handler(request)

    def _h_set_locale(self, req: Request) -> Response:
        r = req  # type: SetLocaleRequest
        assert isinstance(r, SetLocaleRequest)
        self._c.set_locale(r.locale)
        return Response()

    def _h_set_joy(self, req: Request) -> Response:
        r = req  # type: SetJoystickModeRequest
        assert isinstance(r, SetJoystickModeRequest)
        self._c.app_model.use_joystick = r.use_joystick
        return Response()

    def _h_url(self, req: Request) -> Response:
        r = req  # type: OpenUrlRequest
        assert isinstance(r, OpenUrlRequest)
        ok = self._c.launch.open_url(r.url)
        return Response(ok)

    def _h_start_game(self, req: Request) -> Response:
        self._c.enter_game()
        return Response()

    def _h_return_menu(self, req: Request) -> Response:
        self._c.enter_menu()
        return Response()

    def _h_settings(self, req: Request) -> Response:
        self._c.app_model.settings_open = True
        return Response()

    def _h_tick(self, req: Request) -> Response:
        r = req  # type: TickRequest
        assert isinstance(r, TickRequest)
        self._c.tick_game(r.dt)
        return Response()

    def _h_move(self, req: Request) -> Response:
        r = req  # type: MovePlayerRequest
        assert isinstance(r, MovePlayerRequest)
        if self._c.game_model:
            self._c.game_play.move_player(self._c.game_model, r.ix, r.iy, r.dt)
        return Response()

    def _h_melee(self, req: Request) -> Response:
        if self._c.game_model:
            self._c.game_play.try_melee(self._c.game_model)
        return Response()

    def _h_ranged(self, req: Request) -> Response:
        if self._c.game_model:
            self._c.game_play.try_ranged(self._c.game_model)
        return Response()

    def _h_pause(self, req: Request) -> Response:
        r = req  # type: PauseGameRequest
        assert isinstance(r, PauseGameRequest)
        if self._c.game_model:
            self._c.game_model.paused = r.paused
        return Response()

    def _h_resume(self, req: Request) -> Response:
        if self._c.game_model:
            self._c.game_model.paused = False
        return Response()

    def _h_restart(self, req: Request) -> Response:
        self._c.restart_game_session()
        return Response()

    def _h_use_potion(self, req: Request) -> Response:
        if self._c.game_model:
            self._c.game_play.try_use_potion(self._c.game_model)
        return Response()

    def _h_next_dungeon(self, req: Request) -> Response:
        self._c.advance_dungeon_level()
        return Response()
