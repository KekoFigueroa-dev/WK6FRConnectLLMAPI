"""Anthropic Messages client for POST /enrich. Lazy-imported; never logs secrets."""

from __future__ import annotations

import json
import os

from api.llm.parse import parse_enrichment_text
from api.llm.prompt_loader import load_system_prompt
from api.schemas import EnrichRequest, EnrichResponse

CLIENT_TIMEOUT_SECONDS = 30.0
CLIENT_MAX_RETRIES = 0
MAX_TOKENS = 400
TEMPERATURE = 0.0


def stub_mode_enabled() -> bool:
    return os.environ.get("LLM_STUB") == "1"


def llm_enabled() -> bool:
    return os.environ.get("LLM_ENABLED", "").strip().lower() in {"true", "1", "yes"}


def anthropic_api_key_is_set() -> bool:
    """Boolean-only check. Never log the value, length, prefix, or suffix."""
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def _model_id() -> str:
    model = os.environ.get("ANTHROPIC_MODEL", "").strip()
    if not model:
        raise RuntimeError("ANTHROPIC_MODEL is not set")
    return model


def build_user_payload(request: EnrichRequest) -> str:
    """JSON-encode untrusted title/description. Do not add URLs or prices.

    The payload is sent as the user message only. It is never concatenated
    into the system prompt.
    """
    return json.dumps(
        {
            "title": request.title,
            "description": request.description,
        },
        ensure_ascii=False,
    )


def build_anthropic_client():
    """Construct the SDK client only when a live call is about to be made."""
    # Lazy import so LLM_STUB=1 never initializes Anthropic.
    from anthropic import Anthropic

    if not anthropic_api_key_is_set():
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    return Anthropic(
        api_key=os.environ.get("ANTHROPIC_API_KEY"),
        timeout=CLIENT_TIMEOUT_SECONDS,
        max_retries=CLIENT_MAX_RETRIES,
    )


def _text_from_message(message: object) -> str:
    blocks = getattr(message, "content", None) or []
    parts: list[str] = []
    for block in blocks:
        if getattr(block, "type", None) == "text":
            parts.append(getattr(block, "text", "") or "")
    return "".join(parts)


def complete_enrichment(request: EnrichRequest) -> EnrichResponse:
    """Call Anthropic and map JSON to EnrichResponse. No repair retry yet."""
    system_prompt = load_system_prompt()
    user_payload = build_user_payload(request)
    client = build_anthropic_client()
    message = client.messages.create(
        model=_model_id(),
        max_tokens=MAX_TOKENS,
        temperature=TEMPERATURE,
        system=system_prompt,
        messages=[
            {
                "role": "user",
                "content": user_payload,
            }
        ],
    )
    # Stage 3: parse, validate, one repair retry, then quarantine.
    return parse_enrichment_text(_text_from_message(message))


__all__ = [
    "anthropic_api_key_is_set",
    "build_anthropic_client",
    "build_user_payload",
    "complete_enrichment",
    "llm_enabled",
    "stub_mode_enabled",
]
