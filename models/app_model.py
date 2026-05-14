"""Application-wide preferences (not gameplay simulation)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class AppModel:
    locale: str = "en"
    use_joystick: bool = False
    settings_open: bool = False
    hud_status: str = ""
    meta: dict = field(default_factory=dict)
