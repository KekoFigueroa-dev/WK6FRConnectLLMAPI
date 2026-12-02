"""Per-page isolation: continue after a failed detail page."""

from . import cache, config
from .catalog import get_html
from .extract import ExtractionError, extract_raw_record, utc_now_iso
from .http_client import FetchError
from .normalize import validate_records, write_json


def process_detail_pages(
    items: list[dict[str, str]],
    stats: dict | None = None,
) -> tuple[list[dict], list[dict], list[dict]]:
    raw_ok: list[dict] = []
    failed_pages: list[dict] = []

    for item in items:
        product_url = item["product_url"]
        try:
            html_bytes = get_html(
                product_url,
                cache.detail_page_cache_path(product_url),
                stats=stats,
            )
            raw_ok.append(
                extract_raw_record(
                    html_bytes.decode("utf-8"),
                    product_url,
                    item["source_page"],
                    utc_now_iso(),
                )
            )
        except FetchError as exc:
            failed_pages.append(
                {
                    "url": product_url,
                    "status": exc.status,
                    "reason": exc.reason,
                }
            )
            continue
        except ExtractionError as exc:
            print(f"FAILED url={product_url} status=None reason=extraction")
            failed_pages.append(
                {
                    "url": product_url,
                    "status": None,
                    "reason": str(exc),
                }
            )
            continue

    valid, invalid = validate_records(raw_ok)
    write_json(config.BOOKS_JSON, valid)
    write_json(config.ERRORS_JSON, invalid)
    return valid, invalid, failed_pages
