"""Loads string tables from `flet_app/resources/lang` Python modules."""

from __future__ import annotations

import importlib


class LocalizationService:
    def __init__(self) -> None:
        self._strings: dict[str, str] = {}
        self.locale = "en"

    def load(self, locale: str) -> None:
        self.locale = locale if locale in {"en", "pt"} else "en"
        try:
            mod = importlib.import_module(f"resources.lang.{self.locale}")
            raw = getattr(mod, "STRINGS", None)
            self._strings = dict(raw) if isinstance(raw, dict) else {}
        except (ImportError, ModuleNotFoundError):
            self._strings = {}

    def tr(self, key: str) -> str:
        return self._strings.get(key, key)
