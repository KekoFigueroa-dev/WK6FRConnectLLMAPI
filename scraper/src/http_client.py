"""Single HTTP GET with identifying User-Agent, timeout, and status check."""

import requests

from . import config


def fetch(url: str) -> tuple[int, bytes]:
    response = requests.get(
        url,
        headers={"User-Agent": config.USER_AGENT},
        timeout=config.TIMEOUT_SECONDS,
    )
    if response.status_code != 200:
        raise RuntimeError(
            f"Unexpected HTTP status {response.status_code} for {url}"
        )
    return response.status_code, response.content
