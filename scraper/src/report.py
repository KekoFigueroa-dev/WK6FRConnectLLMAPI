"""Run timing and run-report.json writing."""

import time
from datetime import datetime, timezone

from . import config
from .normalize import display_output_path, write_json


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def start_timer() -> float:
    return time.monotonic()


def duration_seconds(started_monotonic: float) -> float:
    return round(time.monotonic() - started_monotonic, 2)


def empty_stats() -> dict:
    return {"cache_hits": 0, "pages_fetched": 0, "retries": 0}


def write_run_report(report: dict) -> None:
    write_json(config.RUN_REPORT_JSON, report)


def build_run_report(
    *,
    started_at: str,
    duration: float,
    stats: dict,
    catalogue_pages: int,
    discovered: int,
    unique_urls: int,
    detail_pages: int,
    valid_records: int,
    invalid_records: int,
    failed_pages: list[dict],
    run_mode: str,
) -> dict:
    return {
        "started_at": started_at,
        "duration_seconds": duration,
        "pages_fetched": stats.get("pages_fetched", 0),
        "cache_hits": stats.get("cache_hits", 0),
        "valid_records": valid_records,
        "invalid_records": invalid_records,
        "failed_pages": len(failed_pages),
        "failed_page_urls": [item["url"] for item in failed_pages],
        "failure_reasons": failed_pages,
        "catalogue_pages": catalogue_pages,
        "discovered_urls": discovered,
        "unique_urls": unique_urls,
        "detail_pages": detail_pages,
        "retries": stats.get("retries", 0),
        "run_mode": run_mode,
        "report_path": display_output_path(config.RUN_REPORT_JSON),
    }
