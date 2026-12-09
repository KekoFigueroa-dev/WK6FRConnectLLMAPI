"""Unit tests for untrusted model-text parsing. No provider calls."""

from __future__ import annotations

import pytest

from api.llm.parse import UnusableModelResponse, parse_enrichment_text
from api.schemas import EnrichResponse

_VALID = {
    "category": "fiction",
    "summary": "Two travelers never reach the sea.",
    "quality_flags": [],
    "confidence": 0.81,
    "needs_review": False,
}


def test_plain_json_parses() -> None:
    import json

    body = parse_enrichment_text(json.dumps(_VALID))
    assert isinstance(body, EnrichResponse)
    assert body.category.value == "fiction"


def test_fenced_json_parses() -> None:
    import json

    text = f"```json\n{json.dumps(_VALID)}\n```"
    body = parse_enrichment_text(text)
    assert body.category.value == "fiction"


def test_json_with_surrounding_text_parses() -> None:
    import json

    text = "Sure, here is the object:\n" + json.dumps(_VALID) + "\nThanks."
    body = parse_enrichment_text(text)
    assert body.summary == "Two travelers never reach the sea."


def test_malformed_json_rejected() -> None:
    with pytest.raises(UnusableModelResponse, match="malformed JSON"):
        parse_enrichment_text("Sure! {{{not-json")


def test_unknown_category_rejected() -> None:
    payload = dict(_VALID, category="romance")
    import json

    with pytest.raises(UnusableModelResponse):
        parse_enrichment_text(json.dumps(payload))


def test_missing_field_rejected() -> None:
    payload = dict(_VALID)
    del payload["summary"]
    import json

    with pytest.raises(UnusableModelResponse):
        parse_enrichment_text(json.dumps(payload))


def test_invalid_confidence_rejected() -> None:
    import json

    with pytest.raises(UnusableModelResponse):
        parse_enrichment_text(json.dumps(dict(_VALID, confidence=1.5)))


def test_invalid_quality_flag_rejected() -> None:
    import json

    with pytest.raises(UnusableModelResponse):
        parse_enrichment_text(json.dumps(dict(_VALID, quality_flags=["spam"])))


def test_extra_fields_rejected() -> None:
    import json

    with pytest.raises(UnusableModelResponse):
        parse_enrichment_text(json.dumps(dict(_VALID, extra="nope")))
