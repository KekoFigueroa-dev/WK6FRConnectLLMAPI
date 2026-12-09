"""Public request and response contracts for POST /enrich."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class Category(str, Enum):
    fiction = "fiction"
    nonfiction = "nonfiction"
    other = "other"


class QualityFlag(str, Enum):
    missing_description = "missing_description"
    ambiguous_category = "ambiguous_category"
    insufficient_text = "insufficient_text"


class EnrichRequest(BaseModel):
    """Public enrich input. Title and description only; not the scraper BookRecord."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)


class EnrichResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Category
    summary: str = Field(min_length=1, max_length=280)
    quality_flags: list[QualityFlag]
    confidence: float = Field(ge=0.0, le=1.0)
    needs_review: bool
