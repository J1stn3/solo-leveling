"""Base types for the request/response flow used by the dispatcher."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Request:
    """Marker base for all dispatched requests."""

    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class Response:
    ok: bool = True
    message: str = ""
    data: Any = None
