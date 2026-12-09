"""Unit tests for the evaluation runner. HTTP is mocked; Anthropic is not called."""

from __future__ import annotations

import httpx
import pytest

from evals.run_eval import (
    REQUIRED_CASE_COUNT,
    evaluate_cases,
    format_report,
    load_cases,
    main,
)


def test_loads_exactly_eight_cases() -> None:
    cases = load_cases()
    assert len(cases) == REQUIRED_CASE_COUNT == 8
    ids = [case["id"] for case in cases]
    assert len(set(ids)) == 8
    assert {case["expected_category"] for case in cases} <= {
        "fiction",
        "nonfiction",
        "other",
    }


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict | None = None, text: str = "") -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self) -> dict:
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


def _matching_handler(cases: list[dict]):
    def _post(url: str, json: dict, timeout: float, **_kwargs) -> _FakeResponse:
        for case in cases:
            if case["title"] == json["title"]:
                return _FakeResponse(
                    200,
                    {
                        "category": case["expected_category"],
                        "summary": "ok",
                        "quality_flags": [],
                        "confidence": 0.9,
                        "needs_review": False,
                    },
                )
        raise AssertionError("unexpected title")

    return _post


def test_perfect_mocked_run_is_eight_of_eight(monkeypatch: pytest.MonkeyPatch) -> None:
    cases = load_cases()
    posts: list[tuple] = []

    def _post(url: str, json: dict, timeout: float, **_kwargs) -> _FakeResponse:
        posts.append((url, json, timeout))
        return _matching_handler(cases)(url, json, timeout)

    monkeypatch.setattr(httpx, "post", _post)
    result = evaluate_cases(cases, url="http://127.0.0.1:8000/enrich")
    assert result["matched_cases"] == 8
    assert result["total_cases"] == 8
    assert result["category_score"] == "8/8"
    assert result["percentage"] == 100.0
    assert result["prompt_version"] == "enrich-v1"
    assert result["failed_case_ids"] == []
    assert len(posts) == 8


def test_partial_mocked_run_reports_percentage(monkeypatch: pytest.MonkeyPatch) -> None:
    cases = load_cases()

    def _post(url: str, json: dict, timeout: float, **_kwargs) -> _FakeResponse:
        category = "other"
        for case in cases:
            if case["title"] == json["title"]:
                if case["expected_category"] == "fiction":
                    category = "fiction"
                break
        return _FakeResponse(200, {"category": category})

    monkeypatch.setattr(httpx, "post", _post)
    result = evaluate_cases(cases)
    assert result["matched_cases"] == 6
    assert result["percentage"] == 75.0
    assert "case-03-nonfiction-technical" in result["failed_case_ids"]
    assert "case-04-nonfiction-history" in result["failed_case_ids"]
    assert "case-01-fiction-novel" not in result["failed_case_ids"]


def test_non_200_is_failure_without_raw_body(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cases = load_cases()[:1]
    secret_body = "BANANA raw model dump ANTHROPIC_API_KEY=should-not-appear"

    def _post(url: str, json: dict, timeout: float, **_kwargs) -> _FakeResponse:
        return _FakeResponse(503, text=secret_body)

    monkeypatch.setattr(httpx, "post", _post)
    result = evaluate_cases(cases)
    output = capsys.readouterr().out
    report = format_report(result)
    assert result["matched_cases"] == 0
    assert result["failed_case_ids"] == [cases[0]["id"]]
    assert result["failures"][0]["status_code"] == 503
    assert secret_body not in output
    assert secret_body not in report
    assert "ANTHROPIC_API_KEY" not in output
    assert "BANANA" not in output


def test_failed_case_ids_are_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    cases = load_cases()

    def _post(url: str, json: dict, timeout: float, **_kwargs) -> _FakeResponse:
        return _FakeResponse(200, {"category": "fiction"})

    monkeypatch.setattr(httpx, "post", _post)
    result = evaluate_cases(cases)
    assert "case-03-nonfiction-technical" in result["failed_case_ids"]
    report = format_report(result)
    assert "case-03-nonfiction-technical" in report
    assert "expected=nonfiction" in report
    assert "returned=fiction" in report


def test_one_http_request_per_case(monkeypatch: pytest.MonkeyPatch) -> None:
    cases = load_cases()
    seen: list[str] = []

    def _post(url: str, json: dict, timeout: float, **_kwargs) -> _FakeResponse:
        seen.append(json["title"])
        return _FakeResponse(200, {"category": "other"})

    monkeypatch.setattr(httpx, "post", _post)
    evaluate_cases(cases)
    assert len(seen) == 8
    assert seen == [case["title"] for case in cases]


def test_runner_stdout_omits_descriptions_and_secrets(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cases = load_cases()

    def _post(url: str, json: dict, timeout: float, **_kwargs) -> _FakeResponse:
        return _FakeResponse(200, {"category": cases[0]["expected_category"]})

    monkeypatch.setattr(httpx, "post", _post)
    evaluate_cases([cases[0]])
    output = capsys.readouterr().out
    assert cases[0]["description"] not in output
    assert "ANTHROPIC_API_KEY" not in output
    assert "sk-" not in output


def test_main_uses_httpx_post_once_per_case(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def _post(url: str, json: dict, timeout: float, **_kwargs) -> _FakeResponse:
        calls["n"] += 1
        return _FakeResponse(200, {"category": "other"})

    monkeypatch.setattr(httpx, "post", _post)
    code = main(["--url", "http://127.0.0.1:8000/enrich", "--timeout", "5"])
    assert calls["n"] == 8
    assert code in {0, 1}


def test_http_error_is_failed_case_without_traceback_text(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def _post(url: str, json: dict, timeout: float, **_kwargs) -> _FakeResponse:
        raise httpx.ConnectError("secret-socket-details")

    monkeypatch.setattr(httpx, "post", _post)
    result = evaluate_cases(load_cases()[:1])
    output = capsys.readouterr().out
    assert result["matched_cases"] == 0
    assert "secret-socket-details" not in output
    assert "secret-socket-details" not in format_report(result)
