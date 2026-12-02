"""Entry point: Stage 1 fetch/cache, Stage 2 catalogue discovery."""

import argparse

from . import config
from .catalog import discover_catalogue, get_html


def run_stage_1() -> None:
    url = config.CATALOGUE_PAGE_1_URL
    cache_path = config.CATALOGUE_PAGE_1_CACHE
    get_html(url, cache_path)


def run_stage_2() -> None:
    catalogue_pages, discovered, unique_urls = discover_catalogue()
    print(f"catalogue_pages={catalogue_pages}")
    print(f"discovered={discovered}")
    print(f"unique_urls={len(unique_urls)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Polite Books to Scrape scraper")
    parser.add_argument(
        "--stage",
        type=int,
        choices=[1, 2],
        default=1,
        help="1 = fetch/cache catalogue page 1; 2 = discover three catalogue pages",
    )
    args = parser.parse_args()

    if args.stage == 2:
        run_stage_2()
        return
    run_stage_1()


if __name__ == "__main__":
    main()
