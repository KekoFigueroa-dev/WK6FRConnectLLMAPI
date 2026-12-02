"""Entry point: Stages 1–5 of the polite scraper."""

import argparse
import json

from . import config
from .catalog import discover_catalogue, get_html
from .extract import extract_discovered_books
from .normalize import display_output_path, store_records
from .pipeline import process_detail_pages
from .report import (
    build_run_report,
    duration_seconds,
    empty_stats,
    start_timer,
    utc_now_iso,
    write_run_report,
)


def run_stage_1() -> None:
    url = config.CATALOGUE_PAGE_1_URL
    cache_path = config.CATALOGUE_PAGE_1_CACHE
    get_html(url, cache_path)


def run_stage_2() -> None:
    catalogue_pages, discovered, unique_items = discover_catalogue()
    print(f"catalogue_pages={catalogue_pages}")
    print(f"discovered={discovered}")
    print(f"unique_urls={len(unique_items)}")


def run_stage_3() -> None:
    catalogue_pages, discovered, unique_items = discover_catalogue()
    print(f"catalogue_pages={catalogue_pages}")
    print(f"discovered={discovered}")
    print(f"unique_urls={len(unique_items)}")

    records = extract_discovered_books(unique_items)
    print(json.dumps(records[0], indent=2, ensure_ascii=False))
    print(f"detail_pages={len(records)}")


def run_stage_4() -> None:
    catalogue_pages, discovered, unique_items = discover_catalogue()
    print(f"catalogue_pages={catalogue_pages}")
    print(f"discovered={discovered}")
    print(f"unique_urls={len(unique_items)}")

    records = extract_discovered_books(unique_items)
    print(f"detail_pages={len(records)}")

    valid, errors = store_records(records)
    print(f"valid_records={len(valid)}")
    print(f"invalid_records={len(errors)}")
    print(f"books_path={display_output_path(config.BOOKS_JSON)}")
    print(f"errors_path={display_output_path(config.ERRORS_JSON)}")


def run_stage_5(*, inject_failure: bool) -> None:
    started_at = utc_now_iso()
    started = start_timer()
    stats = empty_stats()
    run_mode = "inject-failure" if inject_failure else "clean"

    catalogue_pages, discovered, unique_items = discover_catalogue(stats=stats)
    print(f"catalogue_pages={catalogue_pages}")
    print(f"discovered={discovered}")
    print(f"unique_urls={len(unique_items)}")

    detail_items = list(unique_items)
    if inject_failure:
        detail_items.append(
            {
                "product_url": config.INJECTED_FAILURE_URL,
                "source_page": config.CATALOGUE_PAGE_1_URL,
            }
        )

    valid, invalid, failed_pages = process_detail_pages(detail_items, stats=stats)
    report = build_run_report(
        started_at=started_at,
        duration=duration_seconds(started),
        stats=stats,
        catalogue_pages=catalogue_pages,
        discovered=discovered,
        unique_urls=len(unique_items),
        detail_pages=len(detail_items),
        valid_records=len(valid),
        invalid_records=len(invalid),
        failed_pages=failed_pages,
        run_mode=run_mode,
    )
    write_run_report(report)

    print(f"valid_records={len(valid)}")
    print(f"invalid_records={len(invalid)}")
    print(f"failed_pages={len(failed_pages)}")
    print(f"books_path={display_output_path(config.BOOKS_JSON)}")
    print(f"errors_path={display_output_path(config.ERRORS_JSON)}")
    print(f"report_path={display_output_path(config.RUN_REPORT_JSON)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Polite Books to Scrape scraper")
    parser.add_argument(
        "--stage",
        type=int,
        choices=[1, 2, 3, 4, 5],
        default=None,
        help="Optional checkpoint: 1=cache; 2=discover; 3=extract; 4=store; 5=report. "
        "Omit to run the full clean pipeline.",
    )
    parser.add_argument(
        "--inject-failure",
        action="store_true",
        help="Append one nonexistent Books to Scrape URL (full pipeline / Stage 5 only)",
    )
    args = parser.parse_args()

    if args.stage == 1:
        run_stage_1()
        return
    if args.stage == 2:
        run_stage_2()
        return
    if args.stage == 3:
        run_stage_3()
        return
    if args.stage == 4:
        run_stage_4()
        return
    run_stage_5(inject_failure=args.inject_failure)


if __name__ == "__main__":
    main()
