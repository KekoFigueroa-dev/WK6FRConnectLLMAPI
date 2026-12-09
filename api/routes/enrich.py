"""POST /enrich — stub, kill switch, or Anthropic. No raw model text to callers."""

from fastapi import APIRouter, HTTPException, status

from api.llm.client import (
    RepairFailedError,
    complete_enrichment,
    llm_enabled,
    stub_mode_enabled,
)
from api.llm.errors import TIMEOUT, ProviderCallError
from api.schemas import Category, EnrichRequest, EnrichResponse, QualityFlag

# Untrusted title/description stay on EnrichRequest and are JSON-encoded as the
# user message only. Never concatenate them into the system prompt.

router = APIRouter()

_STUB_SUMMARY = "A deterministic one-sentence book summary generated in stub mode."
_MISSING_SUMMARY = "Not enough text to summarize this record with confidence."
_DISABLED_DETAIL = "Live LLM integration is not enabled."
_UNVALIDATED_DETAIL = "The model response could not be validated."
_PROVIDER_DETAIL = "The model request failed."
_TIMEOUT_DETAIL = "The model request timed out."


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
    if not llm_enabled():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_DISABLED_DETAIL,
        )
    try:
        return complete_enrichment(payload)
    except RepairFailedError:
        raise HTTPException(
            status_code=422,
            detail=_UNVALIDATED_DETAIL,
        ) from None
    except ProviderCallError as exc:
        if exc.classification == TIMEOUT:
            raise HTTPException(
                status_code=504,
                detail=_TIMEOUT_DETAIL,
            ) from None
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_PROVIDER_DETAIL,
        ) from None
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_PROVIDER_DETAIL,
        ) from None
