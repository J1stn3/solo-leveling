"""Opens external URLs (credits, etc.)."""

from __future__ import annotations

import webbrowser


class LaunchService:
    @staticmethod
    def open_url(url: str) -> bool:
        if not url:
            return False
        try:
            webbrowser.open(url)
            return True
        except Exception:
            return False
