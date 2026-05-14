"""Application-level requests (menu, settings, locale, URLs)."""

from __future__ import annotations

from dataclasses import dataclass

from requests.base import Request


@dataclass
class SetLocaleRequest(Request):
    locale: str = "en"


@dataclass
class SetJoystickModeRequest(Request):
    use_joystick: bool = False


@dataclass
class OpenUrlRequest(Request):
    url: str = ""


@dataclass
class StartGameRequest(Request):
    """Navigate from menu into the game view."""


@dataclass
class ReturnToMenuRequest(Request):
    """Leave gameplay back to main menu."""


@dataclass
class ShowSettingsRequest(Request):
    """Open settings UI (language + control mode)."""
