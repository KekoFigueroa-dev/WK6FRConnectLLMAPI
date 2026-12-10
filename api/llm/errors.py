"""Classify Anthropic/provider failures. Never expose exception text to callers."""

from __future__ import annotations

TIMEOUT = "timeout"
RETRYABLE_RATE_LIMIT = "retryable_rate_limit"
RETRYABLE_SERVER_ERROR = "retryable_server_error"
NON_RETRYABLE_CLIENT_ERROR = "non_retryable_client_error"
AUTHENTICATION_OR_PERMISSION_ERROR = "authentication_or_permission_error"
UNKNOWN_PROVIDER_ERROR = "unknown_provider_error"

RETRYABLE_CLASSIFICATIONS = frozenset(
    {TIMEOUT, RETRYABLE_RATE_LIMIT, RETRYABLE_SERVER_ERROR}
)


class ProviderCallError(Exception):
    """Controlled provider failure after optional bounded retries."""

    def __init__(self, classification: str) -> None:
        self.classification = classification
        super().__init__(classification)


def status_code_of(exc: BaseException) -> int | None:
    code = getattr(exc, "status_code", None)
    if isinstance(code, int):
        return code
    response = getattr(exc, "response", None)
    if response is None:
        return None
    nested = getattr(response, "status_code", None)
    if isinstance(nested, int):
        return nested
    return None


def retry_after_seconds(exc: BaseException) -> float | None:
    """Numeric Retry-After seconds from a provider exception, if present and valid."""
    response = getattr(exc, "response", None)
    if response is None:
        return None
    headers = getattr(response, "headers", None)
    if headers is None:
        return None
    raw = None
    getter = getattr(headers, "get", None)
    if callable(getter):
        raw = getter("retry-after")
        if raw is None:
            raw = getter("Retry-After")
    elif isinstance(headers, dict):
        raw = headers.get("retry-after", headers.get("Retry-After"))
    if raw is None:
        return None
    try:
        value = float(str(raw).strip())
    except (TypeError, ValueError):
        return None
    if value < 0:
        return None
    return value


def classify_provider_error(exc: BaseException) -> str:
    """Map a provider exception to a stable classification string."""
    timeout_types: tuple[type[BaseException], ...] = (TimeoutError,)
    auth_types: tuple[type[BaseException], ...] = ()
    permission_types: tuple[type[BaseException], ...] = ()
    rate_types: tuple[type[BaseException], ...] = ()
    bad_request_types: tuple[type[BaseException], ...] = ()
    try:
        from anthropic import (
            APITimeoutError,
            AuthenticationError,
            BadRequestError,
            PermissionDeniedError,
            RateLimitError,
        )

        timeout_types = (APITimeoutError, TimeoutError)
        auth_types = (AuthenticationError,)
        permission_types = (PermissionDeniedError,)
        rate_types = (RateLimitError,)
        bad_request_types = (BadRequestError,)
    except ImportError:
        pass

    if isinstance(exc, timeout_types) or "timeout" in type(exc).__name__.lower():
        return TIMEOUT

    code = status_code_of(exc)
    if isinstance(exc, rate_types) or code == 429:
        return RETRYABLE_RATE_LIMIT
    if (
        isinstance(exc, auth_types)
        or isinstance(exc, permission_types)
        or code in {401, 403}
    ):
        return AUTHENTICATION_OR_PERMISSION_ERROR
    if isinstance(exc, bad_request_types) or code == 400:
        return NON_RETRYABLE_CLIENT_ERROR
    if code is not None and 500 <= code <= 599:
        return RETRYABLE_SERVER_ERROR
    if code is not None and 400 <= code < 500:
        return NON_RETRYABLE_CLIENT_ERROR
    return UNKNOWN_PROVIDER_ERROR


def is_retryable(classification: str) -> bool:
    # Timeouts, 429, and 5xx only. 400, 401, and 403 would burn quota without recovery.
    return classification in RETRYABLE_CLASSIFICATIONS
