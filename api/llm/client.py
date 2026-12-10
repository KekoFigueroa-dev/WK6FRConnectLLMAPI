"""Anthropic Messages client for POST /enrich. Lazy-imported; never logs secrets."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from api.llm.cost_log import emit_llm_call_log
from api.llm.errors import ProviderCallError, classify_provider_error, is_retryable
from api.llm.parse import UnusableModelResponse, parse_enrichment_text
from api.llm.prompt_loader import PROMPT_VERSION, load_system_prompt
from api.llm.quarantine import write_quarantine_record
from api.llm.retry import (
    MAX_PROVIDER_ATTEMPTS,
    backoff_seconds,
    duration_ms,
    now_seconds,
    sleep_seconds,
)
from api.schemas import EnrichRequest, EnrichResponse

CLIENT_TIMEOUT_SECONDS = 30.0
# Application code owns retries. Leaving SDK retries on would multiply paid calls.
CLIENT_MAX_RETRIES = 0
MAX_TOKENS = 400
# One initial logical call plus exactly one schema-repair call.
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
    # Lazy import: stub and kill-switch paths never load the provider SDK.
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


def _cost_record(
    *,
    model: str | None,
    input_tokens: int | None,
    output_tokens: int | None,
    duration_ms_value: int,
    repair_count: int,
    provider_attempt: int,
    outcome: str,
) -> dict[str, Any]:
    return {
        "event": "llm_call",
        "prompt_version": PROMPT_VERSION,
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "duration_ms": duration_ms_value,
        "repair_count": repair_count,
        "provider_attempt": provider_attempt,
        "outcome": outcome,
    }


def _create_message_once(
    *,
    client: object,
    system: str,
    messages: list[dict[str, str]],
) -> ModelCallResult:
    """Single provider transport call. Does not parse or retry."""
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


def create_message(
    *,
    client: object,
    system: str,
    messages: list[dict[str, str]],
    repair_count: int = 0,
) -> ModelCallResult:
    """Provider transport with bounded transient retries. Does not parse text."""
    last_classification = "unknown_provider_error"
    configured_model = _model_id()
    for provider_attempt in range(1, MAX_PROVIDER_ATTEMPTS + 1):
        started = now_seconds()
        try:
            result = _create_message_once(
                client=client,
                system=system,
                messages=messages,
            )
        except Exception as exc:
            elapsed = duration_ms(started)
            classification = classify_provider_error(exc)
            emit_llm_call_log(
                _cost_record(
                    model=configured_model,
                    input_tokens=None,
                    output_tokens=None,
                    duration_ms_value=elapsed,
                    repair_count=repair_count,
                    provider_attempt=provider_attempt,
                    outcome=classification,
                )
            )
            last_classification = classification
            if (
                not is_retryable(classification)
                or provider_attempt >= MAX_PROVIDER_ATTEMPTS
            ):
                raise ProviderCallError(classification) from None
            sleep_seconds(backoff_seconds(provider_attempt, exc))
            continue
        emit_llm_call_log(
            _cost_record(
                model=result.model or configured_model,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                duration_ms_value=duration_ms(started),
                repair_count=repair_count,
                provider_attempt=provider_attempt,
                outcome="success",
            )
        )
        return result
    raise ProviderCallError(last_classification)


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
        repair_count=0,
    )
    parsed, first_error = _try_parse(first.text)
    if parsed is not None:
        return parsed

    # One repair only: a second model call is enough to recover fences/typos
    # without unbounded extra spend on persistently invalid output.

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
        repair_count=1,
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
    "CLIENT_MAX_RETRIES",
    "CLIENT_TIMEOUT_SECONDS",
    "MAX_MODEL_ATTEMPTS",
    "MAX_PROVIDER_ATTEMPTS",
    "ModelCallResult",
    "ProviderCallError",
    "RepairFailedError",
    "anthropic_api_key_is_set",
    "build_anthropic_client",
    "build_user_payload",
    "complete_enrichment",
    "create_message",
    "llm_enabled",
    "stub_mode_enabled",
]
