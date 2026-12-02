"""Normalize prices, validate records, and write JSON outputs."""

import json
import re
from pathlib import Path

from pydantic import ValidationError

from . import cache, config
from .models import BookRecord

_PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)")


def parse_price_gbp(price_text: str) -> float:
    if not isinstance(price_text, str):
        raise ValueError("price_text must be a string")
    match = _PRICE_RE.search(price_text.strip().replace(",", ""))
    if match is None:
        raise ValueError(f"Could not parse numeric price from {price_text!r}")
    return float(match.group(1))


def dedupe_by_product_url(records: list[dict]) -> list[dict]:
    seen: set[str] = set()
    unique: list[dict] = []
    for record in records:
        url = record.get("product_url")
        if not isinstance(url, str) or url in seen:
            continue
        seen.add(url)
        unique.append(record)
    return unique


def normalize_record(raw: dict) -> dict:
    normalized = dict(raw)
    normalized["price_gbp"] = parse_price_gbp(raw.get("price_text", ""))
    return normalized


def validate_records(raw_records: list[dict]) -> tuple[list[dict], list[dict]]:
    valid: list[dict] = []
    errors: list[dict] = []

    for raw in dedupe_by_product_url(raw_records):
        try:
            book = BookRecord.model_validate(normalize_record(raw))
        except (ValidationError, ValueError, TypeError, KeyError) as exc:
            errors.append(
                {
                    "product_url": raw.get("product_url"),
                    "error": str(exc),
                    "record": raw,
                }
            )
            continue
        valid.append(book.model_dump(mode="json"))

    return valid, errors


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def store_records(raw_records: list[dict]) -> tuple[list[dict], list[dict]]:
    valid, errors = validate_records(raw_records)
    write_json(config.BOOKS_JSON, valid)
    write_json(config.ERRORS_JSON, errors)
    return valid, errors


def display_output_path(path: Path) -> str:
    return cache.display_path(path)
