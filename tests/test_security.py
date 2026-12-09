"""Auth and rate-limit tests. Mocks only; no Anthropic network calls."""

from __future__ import annotations

import hmac
import json

import pytest
from fastapi.testclient import TestClient

from api.app import app
from api.security.auth import keys_match
from api.security.rate_limit import limiter
from tests.conftest import AUTH_HEADERS, TEST_API_KEY

_PAYLOAD = {
    "title": "Harbor Lights",
    "description": "A made-up story set in a coastal town.",
}


@pytest.fixture()
def anonymous_client() -> TestClient:
    return TestClient(app)


def test_health_works_without_api_key(anonymous_client: TestClient) -> None:
    response = anonymous_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_enrich_without_api_key_returns_401(
    anonymous_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: (_ for _ in ()).throw(AssertionError("unauthorized must not call Anthropic")),
    )
    response = anonymous_client.post("/enrich", json=_PAYLOAD)
    assert response.status_code == 401
    body = response.json()
    assert body == {"error": "unauthorized", "message": "Invalid API key."}
    dumped = json.dumps(body)
    assert TEST_API_KEY not in dumped
    assert "ANTHROPIC" not in dumped


def test_enrich_invalid_key_returns_401(
    anonymous_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: (_ for _ in ()).throw(AssertionError("invalid key must not call Anthropic")),
    )
    response = anonymous_client.post(
        "/enrich",
        json=_PAYLOAD,
        headers={"X-API-Key": "wrong-key"},
    )
    assert response.status_code == 401
    assert response.json()["error"] == "unauthorized"
    assert "wrong-key" not in json.dumps(response.json())


def test_missing_api_access_key_fails_closed(
    anonymous_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("API_ACCESS_KEY", raising=False)
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: (_ for _ in ()).throw(AssertionError("unconfigured auth must not call Anthropic")),
    )
    response = anonymous_client.post(
        "/enrich",
        json=_PAYLOAD,
        headers=AUTH_HEADERS,
    )
    assert response.status_code == 503
    assert response.json()["error"] == "configuration_error"
    assert TEST_API_KEY not in json.dumps(response.json())


def test_valid_api_key_allows_enrich_in_stub(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_STUB", "1")
    response = client.post("/enrich", json=_PAYLOAD)
    assert response.status_code == 200
    assert response.json()["category"] in {"fiction", "nonfiction", "other"}


def test_keys_match_uses_compare_digest(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[tuple[bytes, bytes]] = []

    def _capture(left: bytes, right: bytes) -> bool:
        called.append((left, right))
        return hmac.compare_digest(left, right)

    monkeypatch.setattr("api.security.auth.secrets.compare_digest", _capture)
    assert keys_match(TEST_API_KEY, TEST_API_KEY) is True
    assert keys_match("other", TEST_API_KEY) is False
    assert called
    assert all(len(left) == len(right) == 32 for left, right in called)


def test_rate_limiter_allows_configured_requests_then_429(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_STUB", "1")
    monkeypatch.setenv("RATE_LIMIT_MAX_REQUESTS", "3")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    limiter.reset()
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: (_ for _ in ()).throw(AssertionError("rate limit must not call Anthropic")),
    )
    for _ in range(3):
        assert client.post("/enrich", json=_PAYLOAD).status_code == 200
    blocked = client.post("/enrich", json=_PAYLOAD)
    assert blocked.status_code == 429
    assert blocked.json() == {
        "error": "rate_limited",
        "message": "Too many requests. Try again later.",
    }
    assert blocked.headers.get("retry-after") is not None
    int(blocked.headers["retry-after"])
    assert TEST_API_KEY not in json.dumps(blocked.json())
    assert TEST_API_KEY not in str(blocked.headers)


def test_rate_limiter_resets_after_window(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_STUB", "1")
    monkeypatch.setenv("RATE_LIMIT_MAX_REQUESTS", "1")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    limiter.reset()
    clock = {"now": 1_000.0}
    monkeypatch.setattr("api.security.rate_limit.now_seconds", lambda: clock["now"])
    assert client.post("/enrich", json=_PAYLOAD).status_code == 200
    assert client.post("/enrich", json=_PAYLOAD).status_code == 429
    clock["now"] = 1_000.0 + 60.0
    assert client.post("/enrich", json=_PAYLOAD).status_code == 200
