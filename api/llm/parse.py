"""Extract and validate untrusted model text against EnrichResponse."""

from __future__ import annotations

import json
import re

from typing import Any

from pydantic import ValidationError

from api.schemas import EnrichResponse

_FENCE_RE = re.compile(
    r"```(?:json)?\s*(.*?)\s*```",
    re.DOTALL | re.IGNORECASE,
)


class UnusableModelResponse(ValueError):
    """Raised when the model output cannot be mapped to EnrichResponse."""


def _strip_markdown_fence(text: str) -> str:
    stripped = text.strip()
    match = _FENCE_RE.search(stripped)
    if match:
        return match.group(1).strip()
    if stripped.startswith("```"):
        stripped = stripped[3:]
        if stripped[:4].lower() == "json":
            stripped = stripped[4:]
        stripped = stripped.strip()
        if stripped.endswith("```"):
            stripped = stripped[:-3].strip()
    return stripped


def extract_json_object(text: str) -> dict[str, Any]:
    """Return one JSON object from plain JSON, fenced JSON, or nearby text."""
    if not isinstance(text, str) or not text.strip():
        raise UnusableModelResponse("empty model text")
    candidate = _strip_markdown_fence(text)
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        start = candidate.find("{")
        if start < 0:
            raise UnusableModelResponse("malformed JSON") from None
        try:
            payload, _end = json.JSONDecoder().raw_decode(candidate[start:])
        except json.JSONDecodeError as exc:
            raise UnusableModelResponse("malformed JSON") from exc
    if not isinstance(payload, dict):
        raise UnusableModelResponse("JSON was not an object")
    return payload


def schema_error_summary(exc: ValidationError) -> str:
    """Short field error for repair and quarantine. Not a traceback."""
    errors = exc.errors()
    if not errors:
        return "JSON did not match EnrichResponse"
    first = errors[0]
    loc = ".".join(str(part) for part in first.get("loc", ()))
    message = str(first.get("msg") or "invalid")
    if loc:
        return f"{loc}: {message}"
    return message


def parse_enrichment_text(text: str) -> EnrichResponse:
    """Parse model text into EnrichResponse. Extra fields are rejected."""
    payload = extract_json_object(text)
    try:
        return EnrichResponse.model_validate(payload)
    except ValidationError as exc:
        raise UnusableModelResponse(schema_error_summary(exc)) from None
