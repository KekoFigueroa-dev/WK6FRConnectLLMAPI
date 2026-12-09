"""Unit tests for provider error classification. No live Anthropic calls."""

from __future__ import annotations

from types import SimpleNamespace

from anthropic import (
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    PermissionDeniedError,
    RateLimitError,
)

from api.llm.errors import (
    AUTHENTICATION_OR_PERMISSION_ERROR,
    NON_RETRYABLE_CLIENT_ERROR,
    RETRYABLE_RATE_LIMIT,
    RETRYABLE_SERVER_ERROR,
    TIMEOUT,
    UNKNOWN_PROVIDER_ERROR,
    classify_provider_error,
    is_retryable,
    retry_after_seconds,
)


class _FakeRequest:
    method = "POST"
    url = "https://example.test"
    headers: dict = {}


class _FakeResponse:
    def __init__(self, status_code: int, headers: dict | None = None) -> None:
        self.status_code = status_code
        self.headers = headers or {}
        self.request = _FakeRequest()


def test_timeout_classification() -> None:
    exc = APITimeoutError(request=_FakeRequest())
    assert classify_provider_error(exc) == TIMEOUT
    assert is_retryable(TIMEOUT)


def test_429_classification() -> None:
    exc = RateLimitError(
        "limited",
        response=_FakeResponse(429, {"retry-after": "3"}),
        body=None,
    )
    assert classify_provider_error(exc) == RETRYABLE_RATE_LIMIT
    assert retry_after_seconds(exc) == 3.0


def test_retry_after_invalid_falls_back() -> None:
    exc = RateLimitError(
        "limited",
        response=_FakeResponse(429, {"retry-after": "soon"}),
        body=None,
    )
    assert retry_after_seconds(exc) is None


def test_500_classification() -> None:
    exc = InternalServerError("boom", response=_FakeResponse(500), body=None)
    assert classify_provider_error(exc) == RETRYABLE_SERVER_ERROR


def test_400_401_403_not_retryable() -> None:
    bad = BadRequestError("bad", response=_FakeResponse(400), body=None)
    auth = AuthenticationError("auth", response=_FakeResponse(401), body=None)
    perm = PermissionDeniedError("perm", response=_FakeResponse(403), body=None)
    assert classify_provider_error(bad) == NON_RETRYABLE_CLIENT_ERROR
    assert classify_provider_error(auth) == AUTHENTICATION_OR_PERMISSION_ERROR
    assert classify_provider_error(perm) == AUTHENTICATION_OR_PERMISSION_ERROR
    assert not is_retryable(NON_RETRYABLE_CLIENT_ERROR)
    assert not is_retryable(AUTHENTICATION_OR_PERMISSION_ERROR)


def test_missing_status_code_is_unknown() -> None:
    class Bare(Exception):
        pass

    assert classify_provider_error(Bare("x")) == UNKNOWN_PROVIDER_ERROR
    assert retry_after_seconds(Bare("x")) is None


def test_nested_status_code_without_direct_attribute() -> None:
    class Wrapped(Exception):
        def __init__(self) -> None:
            self.response = SimpleNamespace(status_code=503, headers={})

    assert classify_provider_error(Wrapped()) == RETRYABLE_SERVER_ERROR
