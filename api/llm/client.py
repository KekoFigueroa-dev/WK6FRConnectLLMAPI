"""Anthropic Messages client for POST /enrich. Lazy-imported; never logs secrets."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from api.llm.parse import UnusableModelResponse, parse_enrichment_text
from api.llm.prompt_loader import PROMPT_VERSION, load_system_prompt
from api.llm.quarantine import write_quarantine_record
from api.schemas import EnrichRequest, EnrichResponse

CLIENT_TIMEOUT_SECONDS = 30.0
CLIENT_MAX_RETRIES = 0
MAX_TOKENS = 400
MAX_MODEL_ATTEMPTS = 2

_REPAIR_USER_MESSAGE = (
    "Your previous answer was rejected for this reason: {error}. "
    "Return only corrected JSON matching the schema. "
    "Do not add fields. Do not wrap the JSON in markdown."
)


class RepairFailedError(Exception):
    """Both model attempts failed parse/validation. Public API must return 422."""


@dataclass(frozen=True)
class ModelCallResult:
    text: str
    model: str | None
    input_tokens: int | None
    output_tokens: int | None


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


def _usage_tokens(message: object) -> tuple[int | None, int | None]:
    usage = getattr(message, "usage", None)
    if usage is None:
        return None, None
    return getattr(usage, "input_tokens", None), getattr(usage, "output_tokens", None)


def create_message(
    *,
    client: object,
    system: str,
    messages: list[dict[str, str]],
) -> ModelCallResult:
    """Provider transport only. Does not parse or validate model text."""
    message = client.messages.create(
        model=_model_id(),
        max_tokens=MAX_TOKENS,
        system=system,
        messages=messages,
    )
    input_tokens, output_tokens = _usage_tokens(message)
    return ModelCallResult(
        text=_text_from_message(message),
        model=getattr(message, "model", None) or _model_id(),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )


def _try_parse(text: str) -> tuple[EnrichResponse | None, str | None]:
    try:
        return parse_enrichment_text(text), None
    except UnusableModelResponse as exc:
        return None, str(exc)


def _quarantine_record(
    request: EnrichRequest,
    first: ModelCallResult,
    second: ModelCallResult,
    validation_error: str,
) -> dict[str, Any]:
    return {
        "timestamp": datetime.now(timezone.utc).replace(microsecond=0).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "prompt_version": PROMPT_VERSION,
        "model": second.model or first.model,
        "original_input": {
            "title": request.title,
            "description": request.description,
        },
        "first_raw_model_output": first.text,
        "second_raw_model_output": second.text,
        "validation_error": validation_error,
        "attempts": MAX_MODEL_ATTEMPTS,
    }


def complete_enrichment(request: EnrichRequest) -> EnrichResponse:
    """Call Anthropic, validate, repair once, quarantine on second failure."""
    system_prompt = load_system_prompt()
    user_payload = build_user_payload(request)
    client = build_anthropic_client()
    original_messages = [{"role": "user", "content": user_payload}]

    first = create_message(
        client=client,
        system=system_prompt,
        messages=original_messages,
    )
    parsed, first_error = _try_parse(first.text)
    if parsed is not None:
        return parsed

    repair_messages = [
        {"role": "user", "content": user_payload},
        {"role": "assistant", "content": first.text},
        {
            "role": "user",
            "content": _REPAIR_USER_MESSAGE.format(error=first_error),
        },
    ]
    second = create_message(
        client=client,
        system=system_prompt,
        messages=repair_messages,
    )
    parsed, second_error = _try_parse(second.text)
    if parsed is not None:
        return parsed

    write_quarantine_record(
        _quarantine_record(
            request,
            first,
            second,
            second_error or first_error or "unusable model response",
        )
    )
    raise RepairFailedError


__all__ = [
    "MAX_MODEL_ATTEMPTS",
    "ModelCallResult",
    "RepairFailedError",
    "anthropic_api_key_is_set",
    "build_anthropic_client",
    "build_user_payload",
    "complete_enrichment",
    "create_message",
    "llm_enabled",
    "stub_mode_enabled",
]
