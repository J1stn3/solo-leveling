"""
Windows desktop: detect left/right mouse *clicks* while the cursor is inside the Flet window.

Flet's GestureDetector often misses taps over a game surface; this polls native input when
not running as a web client (page.web is False). FindWindow is cached — refreshing it
periodically handles title bar / DPI changes without calling FindWindow every frame.
"""

from __future__ import annotations

import ctypes
import sys
from dataclasses import dataclass, field

if sys.platform == "win32":
    from ctypes import wintypes as _wt

    _user32 = ctypes.windll.user32

    class _POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    _user32.FindWindowW.argtypes = [_wt.LPCWSTR, _wt.LPCWSTR]
    _user32.FindWindowW.restype = _wt.HWND
    _user32.GetWindowRect.argtypes = [_wt.HWND, ctypes.POINTER(_wt.RECT)]
    _user32.GetWindowRect.restype = _wt.BOOL
    _user32.GetCursorPos.argtypes = [ctypes.POINTER(_POINT)]
    _user32.GetCursorPos.restype = _wt.BOOL
    _user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    _user32.GetAsyncKeyState.restype = ctypes.c_short
else:
    _user32 = None
    _wt = None

_HWND_REFRESH_FRAMES = 120


@dataclass
class _ClickPollState:
    lb: bool = False
    rb: bool = False
    hwnd: int = 0
    frame: int = field(default=0)


def reset_click_poll(state: _ClickPollState) -> None:
    """Call when leaving the game so the next session re-resolves the window handle."""
    state.lb = state.rb = False
    state.hwnd = 0
    state.frame = 0


def poll_windows_clicks(window_title: str, state: _ClickPollState) -> tuple[bool, bool]:
    """
    Returns (left_clicked, right_clicked) for one frame — rising edge, cursor inside window.
    """
    if _user32 is None:
        return False, False

    state.frame += 1
    if state.hwnd == 0 or state.frame % _HWND_REFRESH_FRAMES == 0:
        h = _user32.FindWindowW(None, window_title)
        state.hwnd = int(h) if h else 0

    hwnd = state.hwnd
    if not hwnd:
        return False, False

    rc = _wt.RECT()
    if not _user32.GetWindowRect(_wt.HWND(hwnd), ctypes.byref(rc)):
        state.hwnd = 0
        return False, False

    left, top, right, bottom = int(rc.left), int(rc.top), int(rc.right), int(rc.bottom)
    pt = _POINT()
    _user32.GetCursorPos(ctypes.byref(pt))
    inside = left <= pt.x < right and top <= pt.y < bottom

    lb = (_user32.GetAsyncKeyState(0x01) & 0x8000) != 0
    rb = (_user32.GetAsyncKeyState(0x02) & 0x8000) != 0

    if not inside:
        state.lb, state.rb = lb, rb
        return False, False

    left_click = lb and not state.lb
    right_click = rb and not state.rb
    state.lb, state.rb = lb, rb
    return left_click, right_click
