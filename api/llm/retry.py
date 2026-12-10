"""Bounded exponential backoff with jitter. Sleep and jitter are patchable."""

from __future__ import annotations

import random
import time

from api.llm.errors import (
    RETRYABLE_RATE_LIMIT,
    classify_provider_error,
    retry_after_seconds,
)

MAX_PROVIDER_ATTEMPTS = 3
BACKOFF_SECONDS = (1.0, 2.0)
JITTER_MAX_SECONDS = 0.25


def now_seconds() -> float:
    # Monotonic: NTP or wall-clock jumps must not inflate retry duration_ms.
    return time.monotonic()


def jitter() -> float:
    return random.uniform(0, JITTER_MAX_SECONDS)


def sleep_seconds(seconds: float) -> None:
    time.sleep(seconds)


def duration_ms(started: float) -> int:
    elapsed = now_seconds() - started
    if elapsed < 0:
        return 0
    return int(round(elapsed * 1000))


def backoff_seconds(failed_attempt: int, exc: BaseException) -> float:
    """Delay before the next attempt. failed_attempt is 1 or 2."""
    if classify_provider_error(exc) == RETRYABLE_RATE_LIMIT:
        header = retry_after_seconds(exc)
        if header is not None:
            return header
    index = min(max(failed_attempt, 1), len(BACKOFF_SECONDS)) - 1
    return BACKOFF_SECONDS[index] + jitter()
