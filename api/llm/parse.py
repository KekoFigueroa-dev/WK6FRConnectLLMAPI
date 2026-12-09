"""Turn model text into EnrichResponse. Stage 3 will add repair and quarantine."""

from __future__ import annotations

import json

from pydantic import ValidationError

from api.schemas import EnrichResponse


class UnusableModelResponse(ValueError):
    """Raised when the model output cannot be mapped to EnrichResponse."""


def parse_enrichment_text(text: str) -> EnrichResponse:
    """Parse a JSON object into EnrichResponse. No repair retry in Stage 2."""
    if not isinstance(text, str) or not text.strip():
        raise UnusableModelResponse("empty model text")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise UnusableModelResponse("malformed JSON") from exc
    if not isinstance(payload, dict):
        raise UnusableModelResponse("JSON was not an object")
    try:
        return EnrichResponse.model_validate(payload)
    except ValidationError as exc:
        raise UnusableModelResponse("JSON did not match EnrichResponse") from exc
