"""POST /enrich — Stage 1 stub only. Live provider calls belong in a later LLM service."""

import os

from fastapi import APIRouter, HTTPException, status

from api.schemas import Category, EnrichRequest, EnrichResponse, QualityFlag

# Boundary for later stages: untrusted title/description stay on EnrichRequest.
# Do not concatenate them into a system prompt. A future api/llm service should
# send them only as a separate user payload after JSON-encoding.

router = APIRouter()

_STUB_SUMMARY = "A deterministic one-sentence book summary generated in stub mode."
_MISSING_SUMMARY = "Not enough text to summarize this record with confidence."


def stub_mode_enabled() -> bool:
    return os.environ.get("LLM_STUB") == "1"


def _description_is_blank(description: str | None) -> bool:
    return description is None or description.strip() == ""


def build_stub_response(payload: EnrichRequest) -> EnrichResponse:
    """Return a schema-valid, deterministic enrichment. No network, no provider SDK."""
    if _description_is_blank(payload.description):
        return EnrichResponse(
            category=Category.other,
            summary=_MISSING_SUMMARY,
            quality_flags=[
                QualityFlag.missing_description,
                QualityFlag.insufficient_text,
            ],
            confidence=0.2,
            needs_review=True,
        )
    return EnrichResponse(
        category=Category.fiction,
        summary=_STUB_SUMMARY,
        quality_flags=[],
        confidence=0.85,
        needs_review=False,
    )


@router.post("/enrich", response_model=EnrichResponse)
def enrich(payload: EnrichRequest) -> EnrichResponse:
    if stub_mode_enabled():
        return build_stub_response(payload)
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Live LLM integration is not enabled in Stage 1.",
    )
