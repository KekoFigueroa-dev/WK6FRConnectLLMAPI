"""Pydantic schema for a normalized, validated book record."""

from datetime import datetime, timezone
from typing import Annotated, Optional
from urllib.parse import urlparse

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, field_serializer


def _https_url(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("must be an HTTPS URL")
    stripped = value.strip()
    parsed = urlparse(stripped)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("must be an HTTPS URL")
    return stripped


HttpsUrlStr = Annotated[str, AfterValidator(_https_url)]


class BookRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1)
    product_url: HttpsUrlStr
    price_text: str = Field(min_length=1)
    price_gbp: float
    availability_text: str = Field(min_length=1)
    rating_text: str = Field(min_length=1)
    description: Optional[str] = None
    source_page: HttpsUrlStr
    fetched_at: AwareDatetime

    @field_serializer("fetched_at")
    def serialize_fetched_at(self, value: datetime) -> str:
        return value.astimezone(timezone.utc).replace(microsecond=0).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
