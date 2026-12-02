"""HTTP GET with identifying User-Agent, timeout, delay, and one retry."""

import time

import requests

from . import config


class FetchError(RuntimeError):
    def __init__(self, url: str, status: int | None, reason: str) -> None:
        self.url = url
        self.status = status
        self.reason = reason
        super().__init__(f"FAILED url={url} status={status} reason={reason}")


_last_request_monotonic: float | None = None


def _wait_for_politeness() -> None:
    global _last_request_monotonic
    if _last_request_monotonic is not None:
        elapsed = time.monotonic() - _last_request_monotonic
        remaining = config.REQUEST_DELAY_SECONDS - elapsed
        if remaining > 0:
            time.sleep(remaining)


def _get(url: str) -> requests.Response:
    global _last_request_monotonic
    _wait_for_politeness()
    response = requests.get(
        url,
        headers={"User-Agent": config.USER_AGENT},
        timeout=config.TIMEOUT_SECONDS,
    )
    _last_request_monotonic = time.monotonic()
    return response


def _raise_failed(url: str, status: int | None, reason: str) -> None:
    print(f"FAILED url={url} status={status} reason={reason}")
    raise FetchError(url, status, reason)


def fetch(url: str, stats: dict | None = None) -> tuple[int, bytes]:
    """Perform a real GET. Retry once on timeout or HTTP 5xx. Never retry 404/403."""
    try:
        response = _get(url)
    except requests.Timeout:
        print(f"RETRY url={url} attempt=2 reason=timeout")
        if stats is not None:
            stats["retries"] = stats.get("retries", 0) + 1
        time.sleep(config.RETRY_DELAY_SECONDS)
        try:
            response = _get(url)
        except requests.Timeout:
            _raise_failed(url, None, "timeout")

    if response.status_code == 200:
        return response.status_code, response.content

    if response.status_code in (403, 404):
        reason = "not found" if response.status_code == 404 else "forbidden"
        _raise_failed(url, response.status_code, reason)

    if 500 <= response.status_code <= 599:
        print(f"RETRY url={url} attempt=2 reason=http_{response.status_code}")
        if stats is not None:
            stats["retries"] = stats.get("retries", 0) + 1
        time.sleep(config.RETRY_DELAY_SECONDS)
        try:
            response = _get(url)
        except requests.Timeout:
            _raise_failed(url, None, "timeout")
        if response.status_code == 200:
            return response.status_code, response.content
        _raise_failed(
            url,
            response.status_code,
            f"http_{response.status_code}",
        )

    _raise_failed(url, response.status_code, f"http_{response.status_code}")
    raise AssertionError("unreachable")
