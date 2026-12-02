"""Extract one raw book record from a detail-page product area."""

from datetime import datetime, timezone

from bs4 import BeautifulSoup

from . import cache
from .catalog import get_html


class ExtractionError(RuntimeError):
    """Raised when a required product-area field is missing."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _required_text(element, product_url: str, field: str) -> str:
    if element is None:
        raise ExtractionError(
            f"Missing required field {field!r} on {product_url}"
        )
    text = element.get_text(" ", strip=True)
    if not text:
        raise ExtractionError(
            f"Missing required field {field!r} on {product_url}"
        )
    return text


def _rating_text(element, product_url: str) -> str:
    if element is None:
        raise ExtractionError(
            f"Missing required field 'rating_text' on {product_url}"
        )
    classes = element.get("class") or []
    for name in classes:
        if name != "star-rating":
            return name
    raise ExtractionError(
        f"Missing required field 'rating_text' on {product_url}"
    )


def extract_raw_record(
    html: str,
    product_url: str,
    source_page: str,
    fetched_at: str,
) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    product_main = soup.select_one("div.product_main")
    if product_main is None:
        raise ExtractionError(
            f"Missing required field 'product_main' on {product_url}"
        )

    title = _required_text(product_main.select_one("h1"), product_url, "title")
    price_text = _required_text(
        product_main.select_one(".price_color"), product_url, "price_text"
    )
    availability_text = _required_text(
        product_main.select_one(".availability"), product_url, "availability_text"
    )
    rating_text = _rating_text(
        product_main.select_one("p.star-rating"), product_url
    )

    description_el = soup.select_one("#product_description + p")
    if description_el is None:
        description = None
    else:
        description = description_el.get_text(" ", strip=True) or None

    return {
        "title": title,
        "product_url": product_url,
        "price_text": price_text,
        "availability_text": availability_text,
        "rating_text": rating_text,
        "description": description,
        "source_page": source_page,
        "fetched_at": fetched_at,
    }


def extract_discovered_books(items: list[dict[str, str]]) -> list[dict]:
    records: list[dict] = []
    for item in items:
        product_url = item["product_url"]
        html_bytes = get_html(product_url, cache.detail_page_cache_path(product_url))
        records.append(
            extract_raw_record(
                html_bytes.decode("utf-8"),
                product_url,
                item["source_page"],
                utc_now_iso(),
            )
        )
    return records
