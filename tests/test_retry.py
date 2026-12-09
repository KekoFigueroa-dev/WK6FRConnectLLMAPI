"""Stage 4: timeout, bounded retries, cost logs, kill switch. Mocks only."""

from __future__ import annotations

import json
import logging
from types import SimpleNamespace

import pytest
from anthropic import (
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    PermissionDeniedError,
    RateLimitError,
)
from fastapi.testclient import TestClient

from api.app import app
from api.llm.client import CLIENT_MAX_RETRIES, CLIENT_TIMEOUT_SECONDS
from api.llm.retry import MAX_PROVIDER_ATTEMPTS
from api.schemas import EnrichResponse


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


class _FakeRequest:
    method = "POST"
    url = "https://example.test"
    headers: dict = {}


class _FakeResponse:
    def __init__(self, status_code: int, headers: dict | None = None) -> None:
        self.status_code = status_code
        self.headers = headers or {}
        self.request = _FakeRequest()


def _valid_model_json() -> str:
    return json.dumps(
        {
            "category": "fiction",
            "summary": "Two travelers never reach the sea.",
            "quality_flags": [],
            "confidence": 0.81,
            "needs_review": False,
        }
    )


def _timeout() -> APITimeoutError:
    return APITimeoutError(request=_FakeRequest())


def _status(exc_cls, status_code: int, retry_after: str | None = None):
    headers = {}
    if retry_after is not None:
        headers["retry-after"] = retry_after
    return exc_cls("provider", response=_FakeResponse(status_code, headers), body=None)


class _SequenceMessages:
    def __init__(self, outcomes: list[object], calls: list[dict]) -> None:
        self._outcomes = list(outcomes)
        self.calls = calls

    def create(self, **kwargs: object) -> SimpleNamespace:
        self.calls.append(kwargs)
        if not self._outcomes:
            raise AssertionError("fourth provider call is not allowed")
        item = self._outcomes.pop(0)
        if isinstance(item, BaseException):
            raise item
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=str(item))],
            model=kwargs.get("model"),
            usage=SimpleNamespace(input_tokens=11, output_tokens=7),
        )


class _SequenceAnthropic:
    def __init__(self, outcomes: list[object], calls: list[dict]) -> None:
        self.messages = _SequenceMessages(outcomes, calls)


def _enable_live(
    monkeypatch: pytest.MonkeyPatch, outcomes: list[object]
) -> tuple[list[dict], list[float]]:
    calls: list[dict] = []
    slept: list[float] = []
    monkeypatch.setenv("LLM_STUB", "0")
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    monkeypatch.setenv("ANTHROPIC_MODEL", "test-model-id")
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: _SequenceAnthropic(outcomes, calls),
    )
    def _record_sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr("api.llm.client.sleep_seconds", _record_sleep)
    monkeypatch.setattr("api.llm.retry.sleep_seconds", _record_sleep)
    monkeypatch.setattr("api.llm.retry.jitter", lambda: 0.0)
    return calls, slept


def _payload() -> dict[str, str]:
    return {
        "title": "Harbor Lights",
        "description": "A made-up story set in a coastal town.",
    }


def _cost_events(caplog: pytest.LogCaptureFixture) -> list[dict]:
    events = []
    for record in caplog.records:
        if record.name != "wk6.llm":
            continue
        payload = json.loads(record.getMessage())
        events.append(payload)
    return events


def test_client_timeout_and_max_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    class _FakeAnthropic:
        def __init__(self, **kwargs: object) -> None:
            captured.update(kwargs)

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    monkeypatch.setattr("anthropic.Anthropic", _FakeAnthropic)
    from api.llm.client import build_anthropic_client

    build_anthropic_client()
    assert captured["timeout"] == CLIENT_TIMEOUT_SECONDS
    assert captured["timeout"] <= 30.0
    assert captured["max_retries"] == CLIENT_MAX_RETRIES
    assert CLIENT_MAX_RETRIES == 0
    assert MAX_PROVIDER_ATTEMPTS == 3


def test_timeout_then_success(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="wk6.llm")
    calls, slept = _enable_live(monkeypatch, [_timeout(), _valid_model_json()])
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 200
    EnrichResponse.model_validate(response.json())
    assert len(calls) == 2
    assert slept == [1.0]
    events = _cost_events(caplog)
    assert [e["outcome"] for e in events] == ["timeout", "success"]
    assert [e["provider_attempt"] for e in events] == [1, 2]


def test_429_honors_retry_after(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, slept = _enable_live(
        monkeypatch,
        [_status(RateLimitError, 429, "4"), _valid_model_json()],
    )
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 200
    assert len(calls) == 2
    assert slept == [4.0]


def test_500_then_success_uses_exponential_backoff(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, slept = _enable_live(
        monkeypatch,
        [_status(InternalServerError, 500), _valid_model_json()],
    )
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 200
    assert len(calls) == 2
    assert slept == [1.0]


def test_500_exhausted_returns_503_without_details(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="wk6.llm")
    calls, slept = _enable_live(
        monkeypatch,
        [
            _status(InternalServerError, 500),
            _status(InternalServerError, 500),
            _status(InternalServerError, 500),
        ],
    )
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 503
    assert len(calls) == 3
    assert slept == [1.0, 2.0]
    dumped = json.dumps(response.json())
    assert dumped == json.dumps({"detail": "The model request failed."})
    assert "InternalServer" not in dumped
    events = _cost_events(caplog)
    assert len(events) == 3
    assert all(e["outcome"] == "retryable_server_error" for e in events)
    assert [e["provider_attempt"] for e in events] == [1, 2, 3]


def test_timeout_exhausted_returns_504(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, slept = _enable_live(
        monkeypatch,
        [_timeout(), _timeout(), _timeout()],
    )
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 504
    assert len(calls) == 3
    assert slept == [1.0, 2.0]
    dumped = json.dumps(response.json())
    assert "The model request timed out." in dumped
    assert "docs.anthropic.com" not in dumped
    assert "ANTHROPIC_API_KEY" not in dumped


def test_http_400_is_not_retried(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, slept = _enable_live(monkeypatch, [_status(BadRequestError, 400)])
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 503
    assert len(calls) == 1
    assert slept == []


def test_http_401_is_not_retried(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, slept = _enable_live(monkeypatch, [_status(AuthenticationError, 401)])
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 503
    assert len(calls) == 1
    assert slept == []


def test_http_403_is_not_retried(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, slept = _enable_live(monkeypatch, [_status(PermissionDeniedError, 403)])
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 503
    assert len(calls) == 1
    assert slept == []


def test_success_emits_one_cost_log(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="wk6.llm")
    _enable_live(monkeypatch, [_valid_model_json()])
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 200
    events = _cost_events(caplog)
    assert len(events) == 1
    event = events[0]
    assert event["event"] == "llm_call"
    assert event["prompt_version"] == "enrich-v1"
    assert event["model"] == "test-model-id"
    assert event["input_tokens"] == 11
    assert event["output_tokens"] == 7
    assert isinstance(event["duration_ms"], int)
    assert event["repair_count"] == 0
    assert event["provider_attempt"] == 1
    assert event["outcome"] == "success"
    dumped = json.dumps(event)
    assert "Harbor Lights" not in dumped
    assert "test-not-a-real-key" not in dumped


def test_repair_emits_cost_logs_for_each_logical_call(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="wk6.llm")
    _enable_live(monkeypatch, ["not-json", _valid_model_json()])
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 200
    events = _cost_events(caplog)
    assert [e["repair_count"] for e in events] == [0, 1]
    assert all(e["provider_attempt"] == 1 for e in events)
    assert all(e["outcome"] == "success" for e in events)


def test_disabled_mode_skips_client_retry_and_cost_log(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="wk6.llm")
    monkeypatch.setenv("LLM_STUB", "0")
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: (_ for _ in ()).throw(AssertionError("disabled mode must not construct Anthropic")),
    )
    slept: list[float] = []
    monkeypatch.setattr("api.llm.client.sleep_seconds", slept.append)
    monkeypatch.setattr("api.llm.retry.sleep_seconds", slept.append)
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 503
    assert response.json()["detail"] == "Live LLM integration is not enabled."
    assert slept == []
    assert _cost_events(caplog) == []


def test_stub_mode_skips_anthropic(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_STUB", "1")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: (_ for _ in ()).throw(AssertionError("stub must not construct Anthropic")),
    )
    response = client.post("/enrich", json=_payload())
    assert response.status_code == 200
    EnrichResponse.model_validate(response.json())
