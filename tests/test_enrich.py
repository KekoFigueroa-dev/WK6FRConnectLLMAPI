"""Stage 1 contract tests: validation, stub mode, no live LLM or network."""

from __future__ import annotations

import socket

import pytest
from fastapi.testclient import TestClient

from api.app import app
from api.schemas import EnrichResponse
from tests.conftest import AUTH_HEADERS


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app, headers=AUTH_HEADERS)


@pytest.fixture()
def stub_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("LLM_STUB", "1")
    return TestClient(app, headers=AUTH_HEADERS)


def test_health_returns_200(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_valid_stub_request_returns_200(stub_client: TestClient) -> None:
    response = stub_client.post(
        "/enrich",
        json={
            "title": "The River and the Road",
            "description": "A made-up novel about two travelers who never reach the sea.",
        },
    )
    assert response.status_code == 200
    body = EnrichResponse.model_validate(response.json())
    assert body.category.value in {"fiction", "nonfiction", "other"}
    assert body.summary
    assert 0.0 <= body.confidence <= 1.0


def test_missing_title_returns_400_before_model_call(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_STUB", "0")
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: (_ for _ in ()).throw(AssertionError("invalid input must not call Anthropic")),
    )
    response = client.post(
        "/enrich",
        json={"description": "A made-up blurb with no title."},
    )
    assert response.status_code == 400
    body = response.json()
    assert body["field"] == "title"
    assert "title" in body["message"]


def test_wrong_title_type_returns_400(client: TestClient) -> None:
    response = client.post(
        "/enrich",
        json={"title": 123, "description": "Made-up description."},
    )
    assert response.status_code == 400
    assert response.json()["field"] == "title"


def test_empty_title_returns_400(client: TestClient) -> None:
    response = client.post(
        "/enrich",
        json={"title": "   ", "description": "Made-up description."},
    )
    assert response.status_code == 400
    assert response.json()["field"] == "title"


def test_title_longer_than_200_returns_400(client: TestClient) -> None:
    response = client.post(
        "/enrich",
        json={"title": "A" * 201, "description": "Made-up description."},
    )
    assert response.status_code == 400
    assert response.json()["field"] == "title"


def test_oversized_description_returns_400(client: TestClient) -> None:
    response = client.post(
        "/enrich",
        json={"title": "Made-up Title", "description": "x" * 2001},
    )
    assert response.status_code == 400
    assert response.json()["field"] == "description"


def test_null_description_returns_needs_review(stub_client: TestClient) -> None:
    response = stub_client.post(
        "/enrich",
        json={"title": "Untitled Practice Volume", "description": None},
    )
    assert response.status_code == 200
    body = EnrichResponse.model_validate(response.json())
    assert body.category.value == "other"
    assert body.confidence < 0.5
    assert body.needs_review is True
    flags = {flag.value for flag in body.quality_flags}
    assert "missing_description" in flags or "insufficient_text" in flags


def test_live_mode_returns_503_without_model_call(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("LLM_STUB", raising=False)
    monkeypatch.setenv("LLM_ENABLED", "false")

    def _blocked_client() -> object:
        raise AssertionError("Anthropic client must not initialize")

    monkeypatch.setattr("api.llm.client.build_anthropic_client", _blocked_client)
    response = client.post(
        "/enrich",
        json={
            "title": "Practice Atlas",
            "description": "A made-up travel book used only in tests.",
        },
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Live LLM integration is not enabled."


def test_stub_path_makes_no_external_network_call(
    stub_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _blocked(*_args, **_kwargs):  # noqa: ANN002, ANN003
        raise AssertionError("unexpected network call")

    monkeypatch.setattr(socket.socket, "connect", _blocked)
    monkeypatch.setattr(
        "api.llm.client.build_anthropic_client",
        lambda: (_ for _ in ()).throw(AssertionError("Anthropic client must not initialize")),
    )
    response = stub_client.post(
        "/enrich",
        json={
            "title": "Harbor Lights",
            "description": "A made-up story set in a coastal town.",
        },
    )
    assert response.status_code == 200
