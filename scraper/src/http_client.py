"""HTTP GET with identifying User-Agent, timeout, status check, and delay."""

import time

import requests

from . import config

_last_request_monotonic: float | None = None


def fetch(url: str) -> tuple[int, bytes]:
    """Perform a real GET. Waits at least REQUEST_DELAY_SECONDS after the last GET."""
    global _last_request_monotonic

    if _last_request_monotonic is not None:
        elapsed = time.monotonic() - _last_request_monotonic
        remaining = config.REQUEST_DELAY_SECONDS - elapsed
        if remaining > 0:
            time.sleep(remaining)

    response = requests.get(
        url,
        headers={"User-Agent": config.USER_AGENT},
        timeout=config.TIMEOUT_SECONDS,
    )
    _last_request_monotonic = time.monotonic()

    if response.status_code != 200:
        raise RuntimeError(
            f"Unexpected HTTP status {response.status_code} for {url}"
        )
    return response.status_code, response.content
