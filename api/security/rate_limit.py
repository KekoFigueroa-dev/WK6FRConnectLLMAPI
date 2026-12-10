"""In-memory fixed-window limiter.

Counts live in this process only. Multiple Render instances or workers each
keep their own window, so horizontal scale needs a shared store (for example Redis).
"""

from __future__ import annotations

import os
import time

DEFAULT_MAX_REQUESTS = 10
DEFAULT_WINDOW_SECONDS = 60


def now_seconds() -> float:
    return time.time()


def max_requests() -> int:
    raw = os.environ.get("RATE_LIMIT_MAX_REQUESTS", str(DEFAULT_MAX_REQUESTS))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_MAX_REQUESTS
    return value if value > 0 else DEFAULT_MAX_REQUESTS


def window_seconds() -> int:
    raw = os.environ.get("RATE_LIMIT_WINDOW_SECONDS", str(DEFAULT_WINDOW_SECONDS))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_WINDOW_SECONDS
    return value if value > 0 else DEFAULT_WINDOW_SECONDS


class FixedWindowLimiter:
    def __init__(self) -> None:
        self._windows: dict[str, tuple[float, int]] = {}

    def reset(self) -> None:
        self._windows.clear()

    def check(
        self,
        bucket: str,
        *,
        limit: int | None = None,
        window: int | None = None,
    ) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        limit = max_requests() if limit is None else limit
        window = window_seconds() if window is None else window
        current = now_seconds()
        started, count = self._windows.get(bucket, (current, 0))
        elapsed = current - started
        if elapsed >= window:
            started, count = current, 0
        if count >= limit:
            remaining = int(window - elapsed)
            if remaining < 1:
                remaining = 1
            return False, remaining
        self._windows[bucket] = (started, count + 1)
        return True, 0


limiter = FixedWindowLimiter()
