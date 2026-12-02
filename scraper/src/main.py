"""Entry point: Stages 1–4 of the polite scraper."""

import argparse
import json

from . import config
from .catalog import discover_catalogue, get_html
from .extract import extract_discovered_books
from .normalize import display_output_path, store_records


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


def main() -> None:
    parser = argparse.ArgumentParser(description="Polite Books to Scrape scraper")
    parser.add_argument(
        "--stage",
        type=int,
        choices=[1, 2, 3, 4],
        default=1,
        help="1=page 1 cache; 2=discover; 3=extract; 4=normalize and store",
    )
    args = parser.parse_args()

    if args.stage == 2:
        run_stage_2()
        return
    if args.stage == 3:
        run_stage_3()
        return
    if args.stage == 4:
        run_stage_4()
        return
    run_stage_1()


if __name__ == "__main__":
    main()
