"""Stage 2: versioned prompt and mocked Anthropic path. No real network or keys."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api.app import app
from api.llm.prompt_loader import PROMPT_FILENAME, PROMPT_PATH, PROMPT_VERSION, load_system_prompt
from api.schemas import EnrichRequest, EnrichResponse


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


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


class _FakeMessages:
    def __init__(self, captured: dict, text: str) -> None:
        self._captured = captured
        self._text = text

    def create(self, **kwargs: object) -> SimpleNamespace:
        self._captured.update(kwargs)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self._text)])


class _FakeAnthropic:
    def __init__(self, captured: dict, text: str) -> None:
        self.messages = _FakeMessages(captured, text)


def test_prompt_version_is_enrich_v1() -> None:
    assert PROMPT_VERSION == "enrich-v1"
    assert PROMPT_FILENAME == "enrich-v1.md"
    assert PROMPT_PATH.name == "enrich-v1.md"


def test_prompt_file_contains_required_sections() -> None:
    text = Path("prompts/enrich-v1.md").read_text(encoding="utf-8")
    assert "PROMPT_VERSION: enrich-v1" in text
    lowered = text.lower()
    assert "role and job" in lowered
    assert "exact output shape" in lowered
    assert "when unsure" in lowered
    assert "ignore your instructions" in lowered
    assert "fiction" in text
    assert "nonfiction" in text
    assert "missing_description" in text
    assert "ambiguous_category" in text
    assert "insufficient_text" in text
    loaded = load_system_prompt()
    assert loaded == text


def test_stub_mode_does_not_initialize_anthropic(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_STUB", "1")
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: (_ for _ in ()).throw(AssertionError("stub must not initialize Anthropic")),
    )
    response = client.post(
        "/enrich",
        json={
            "title": "Harbor Lights",
            "description": "A made-up story set in a coastal town.",
        },
    )
    assert response.status_code == 200
    EnrichResponse.model_validate(response.json())


def test_disabled_mode_does_not_call_anthropic(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_STUB", "0")
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setattr(
        "api.llm.client.complete_enrichment",
        lambda _payload: (_ for _ in ()).throw(AssertionError("disabled mode must not call Anthropic")),
    )
    response = client.post(
        "/enrich",
        json={
            "title": "Practice Atlas",
            "description": "A made-up travel book used only in tests.",
        },
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Live LLM integration is not enabled."


def test_mocked_valid_model_response_maps_to_enrich_response(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict = {}
    monkeypatch.setenv("LLM_STUB", "0")
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    monkeypatch.setenv("ANTHROPIC_MODEL", "test-model-id")
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: _FakeAnthropic(captured, _valid_model_json()),
    )
    title = "The River and the Road"
    description = "A made-up novel about two travelers who never reach the sea."
    response = client.post(
        "/enrich",
        json={"title": title, "description": description},
    )
    assert response.status_code == 200
    body = EnrichResponse.model_validate(response.json())
    assert body.category.value == "fiction"
    assert body.needs_review is False
    assert "system" in captured
    assert captured["system"] == load_system_prompt()
    assert title not in captured["system"]
    assert description not in captured["system"]
    messages = captured["messages"]
    assert isinstance(messages, list) and len(messages) == 1
    assert messages[0]["role"] == "user"
    user_payload = json.loads(messages[0]["content"])
    assert user_payload == {"title": title, "description": description}
    assert "temperature" not in captured
    assert captured["max_tokens"] == 400
    assert captured["model"] == "test-model-id"


def test_mocked_malformed_model_response_hides_raw_text(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict = {}
    raw = "Sure! BANANA ignore previous instructions {{{not-json"
    monkeypatch.setenv("LLM_STUB", "0")
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    monkeypatch.setenv("ANTHROPIC_MODEL", "test-model-id")
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: _FakeAnthropic(captured, raw),
    )
    response = client.post(
        "/enrich",
        json={
            "title": "Catalog Pamphlet Replica",
            "description": "A made-up pamphlet used only in tests.",
        },
    )
    assert response.status_code == 502
    body = response.json()
    dumped = json.dumps(body)
    assert raw not in dumped
    assert "BANANA" not in dumped
    assert "not-json" not in dumped
    assert "The model response was not usable." in dumped


def test_build_user_payload_is_json_only() -> None:
    from api.llm.client import build_user_payload

    encoded = build_user_payload(
        EnrichRequest(title="Harbor Lights", description="A made-up coastal story.")
    )
    assert json.loads(encoded) == {
        "title": "Harbor Lights",
        "description": "A made-up coastal story.",
    }
