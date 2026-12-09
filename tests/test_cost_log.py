"""Stdout cost-log regression. No Anthropic network calls."""

from __future__ import annotations

import json

from api.llm.cost_log import emit_llm_call_log

_REQUIRED = {
    "event",
    "prompt_version",
    "model",
    "input_tokens",
    "output_tokens",
    "duration_ms",
    "repair_count",
    "provider_attempt",
    "outcome",
}


def test_emit_llm_call_log_writes_one_json_line(capsys) -> None:
    emit_llm_call_log(
        {
            "event": "llm_call",
            "prompt_version": "enrich-v1",
            "model": "test-model-id",
            "input_tokens": 11,
            "output_tokens": 7,
            "duration_ms": 42,
            "repair_count": 0,
            "provider_attempt": 1,
            "outcome": "success",
        }
    )
    captured = capsys.readouterr().out
    lines = [line for line in captured.splitlines() if line.strip()]
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert set(payload) >= _REQUIRED
    assert payload["event"] == "llm_call"
    assert payload["outcome"] == "success"
    dumped = json.dumps(payload)
    assert "ANTHROPIC_API_KEY" not in dumped
    assert "Harbor Lights" not in dumped
    assert "sk-" not in dumped


def test_failed_attempt_log_allows_null_tokens(capsys) -> None:
    emit_llm_call_log(
        {
            "event": "llm_call",
            "prompt_version": "enrich-v1",
            "model": "test-model-id",
            "input_tokens": None,
            "output_tokens": None,
            "duration_ms": 18,
            "repair_count": 0,
            "provider_attempt": 2,
            "outcome": "timeout",
        }
    )
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["input_tokens"] is None
    assert payload["output_tokens"] is None
    assert payload["duration_ms"] == 18
    assert payload["outcome"] == "timeout"
    assert "traceback" not in payload
