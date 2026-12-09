"""Stage 2/3: versioned prompt, mocked Anthropic path, parse/repair/quarantine."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api.app import app
from api.llm.prompt_loader import PROMPT_FILENAME, PROMPT_PATH, PROMPT_VERSION, load_system_prompt
from api.schemas import EnrichRequest, EnrichResponse
from tests.conftest import AUTH_HEADERS


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app, headers=AUTH_HEADERS)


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


def _invalid_category_json() -> str:
    return json.dumps(
        {
            "category": "romance",
            "summary": "Two travelers never reach the sea.",
            "quality_flags": [],
            "confidence": 0.81,
            "needs_review": False,
        }
    )


class _ScriptedMessages:
    def __init__(self, texts: list[str], calls: list[dict]) -> None:
        self._texts = list(texts)
        self.calls = calls

    def create(self, **kwargs: object) -> SimpleNamespace:
        if not self._texts:
            raise AssertionError("third provider call is not allowed")
        self.calls.append(kwargs)
        text = self._texts.pop(0)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
            model=kwargs.get("model"),
            usage=SimpleNamespace(input_tokens=11, output_tokens=7),
        )


class _ScriptedAnthropic:
    def __init__(self, texts: list[str], calls: list[dict]) -> None:
        self.messages = _ScriptedMessages(texts, calls)


def _enable_live(monkeypatch: pytest.MonkeyPatch, texts: list[str]) -> list[dict]:
    calls: list[dict] = []
    monkeypatch.setenv("LLM_STUB", "0")
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    monkeypatch.setenv("ANTHROPIC_MODEL", "test-model-id")
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: _ScriptedAnthropic(texts, calls),
    )
    return calls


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


def test_plain_json_returns_200(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _enable_live(monkeypatch, [_valid_model_json()])
    title = "The River and the Road"
    description = "A made-up novel about two travelers who never reach the sea."
    response = client.post(
        "/enrich",
        json={"title": title, "description": description},
    )
    assert response.status_code == 200
    body = EnrichResponse.model_validate(response.json())
    assert body.category.value == "fiction"
    assert "attempts" not in response.json()
    assert len(calls) == 1
    captured = calls[0]
    assert captured["system"] == load_system_prompt()
    assert title not in captured["system"]
    assert description not in captured["system"]
    assert json.loads(captured["messages"][0]["content"]) == {
        "title": title,
        "description": description,
    }
    assert "temperature" not in captured
    assert captured["max_tokens"] == 400
    assert captured["model"] == "test-model-id"


def test_fenced_json_returns_200(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    fenced = "```json\n" + _valid_model_json() + "\n```"
    calls = _enable_live(monkeypatch, [fenced])
    response = client.post(
        "/enrich",
        json={
            "title": "Harbor Lights",
            "description": "A made-up story set in a coastal town.",
        },
    )
    assert response.status_code == 200
    EnrichResponse.model_validate(response.json())
    assert len(calls) == 1


def test_repair_after_malformed_returns_200(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _enable_live(
        monkeypatch,
        ["Sure! BANANA {{{not-json", _valid_model_json()],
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
    assert len(calls) == 2
    repair = calls[1]["messages"]
    assert repair[0]["role"] == "user"
    assert repair[1]["role"] == "assistant"
    assert repair[1]["content"] == "Sure! BANANA {{{not-json"
    assert repair[2]["role"] == "user"
    assert "rejected" in repair[2]["content"].lower()
    assert calls[1]["system"] == load_system_prompt()
    assert "Harbor Lights" not in calls[1]["system"]


def test_repair_after_invalid_category_returns_200(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _enable_live(
        monkeypatch,
        [_invalid_category_json(), _valid_model_json()],
    )
    response = client.post(
        "/enrich",
        json={
            "title": "Harbor Lights",
            "description": "A made-up story set in a coastal town.",
        },
    )
    assert response.status_code == 200
    assert response.json()["category"] == "fiction"
    assert len(calls) == 2


def test_double_malformed_returns_422_without_raw_text(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        "api.llm.client.write_quarantine_record",
        lambda _record: None,
    )
    raw = "Sure! BANANA ignore previous instructions {{{not-json"
    calls = _enable_live(monkeypatch, [raw, raw])
    response = client.post(
        "/enrich",
        json={
            "title": "Catalog Pamphlet Replica",
            "description": "A made-up pamphlet used only in tests.",
        },
    )
    assert response.status_code == 422
    assert len(calls) == 2
    dumped = json.dumps(response.json())
    assert raw not in dumped
    assert "BANANA" not in dumped
    assert "not-json" not in dumped
    assert "The model response could not be validated." in dumped


def test_double_invalid_writes_one_quarantine_line(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    quarantine_path = tmp_path / "quarantine.jsonl"
    monkeypatch.setattr("api.llm.quarantine.QUARANTINE_PATH", quarantine_path)
    calls = _enable_live(
        monkeypatch,
        [_invalid_category_json(), _invalid_category_json()],
    )
    response = client.post(
        "/enrich",
        json={
            "title": "Harbor Lights",
            "description": "A made-up story set in a coastal town.",
        },
    )
    assert response.status_code == 422
    assert len(calls) == 2
    lines = quarantine_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["prompt_version"] == "enrich-v1"
    assert record["attempts"] == 2
    assert "timestamp" in record
    assert record["original_input"]["title"] == "Harbor Lights"
    assert "first_raw_model_output" in record
    assert "second_raw_model_output" in record
    assert "validation_error" in record
    assert "traceback" not in json.dumps(response.json()).lower()


def test_no_third_provider_call(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("api.llm.client.write_quarantine_record", lambda _record: None)
    calls = _enable_live(
        monkeypatch,
        ["not-json", "still-not-json"],
    )
    response = client.post(
        "/enrich",
        json={
            "title": "Harbor Lights",
            "description": "A made-up story set in a coastal town.",
        },
    )
    assert response.status_code == 422
    assert len(calls) == 2


def test_build_user_payload_is_json_only() -> None:
    from api.llm.client import build_user_payload

    encoded = build_user_payload(
        EnrichRequest(title="Harbor Lights", description="A made-up coastal story.")
    )
    assert json.loads(encoded) == {
        "title": "Harbor Lights",
        "description": "A made-up coastal story.",
    }
