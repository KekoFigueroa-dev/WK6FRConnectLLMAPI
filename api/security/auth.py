"""X-API-Key authentication. Never log or return the key."""

from __future__ import annotations

import hashlib
import os
import secrets

API_KEY_HEADER = "X-API-Key"


def configured_access_key() -> str | None:
    value = os.environ.get("API_ACCESS_KEY", "").strip()
    return value or None


def provided_access_key(headers: object) -> str:
    getter = getattr(headers, "get", None)
    if not callable(getter):
        return ""
    raw = getter("x-api-key") or getter(API_KEY_HEADER) or ""
    return raw.strip() if isinstance(raw, str) else ""


def _fingerprint(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


def keys_match(provided: str, expected: str) -> bool:
    # Compare fixed-length hashes so compare_digest stays constant-time even
    # when the submitted key and the configured key have different lengths.
    return secrets.compare_digest(_fingerprint(provided), _fingerprint(expected))


def rate_limit_bucket(provided: str) -> str:
    """Opaque limiter id so the raw API key is never stored as a dict key."""
    return _fingerprint(provided).hex()
