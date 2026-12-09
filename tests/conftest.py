"""Shared test setup. Never load the real .env or a real API key."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.app import app
from api.security.rate_limit import limiter

TEST_API_KEY = "test-not-a-real-key"
AUTH_HEADERS = {"X-API-Key": TEST_API_KEY}


@pytest.fixture(autouse=True)
def _configure_test_security(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_ACCESS_KEY", TEST_API_KEY)
    monkeypatch.setenv("RATE_LIMIT_MAX_REQUESTS", "10")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    limiter.reset()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app, headers=AUTH_HEADERS)


@pytest.fixture()
def anonymous_client() -> TestClient:
    return TestClient(app)
