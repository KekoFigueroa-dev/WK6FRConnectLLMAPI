"""Scraper settings: identity, timeout, delay, URLs, and cache paths."""

from pathlib import Path

# scraper/src/config.py -> scraper/src -> scraper -> repository root
SRC_DIR = Path(__file__).resolve().parent
SCRAPER_DIR = SRC_DIR.parent
REPO_ROOT = SCRAPER_DIR.parent

CATALOGUE_PAGE_1_URL = "https://books.toscrape.com/catalogue/page-1.html"
USER_AGENT = (
    "FlyRankInternship-A9/1.0 "
    "(+https://github.com/KekoFigueroa-dev/Week5PoliteScraperFR)"
)
TIMEOUT_SECONDS = 10
REQUEST_DELAY_SECONDS = 0.5
RETRY_DELAY_SECONDS = 0.5
MAX_CATALOGUE_PAGES = 3
INJECTED_FAILURE_URL = (
    "https://books.toscrape.com/catalogue/not-a-real-book-for-stage-5/index.html"
)

CACHE_DIR = SCRAPER_DIR / "cache"
DETAILS_CACHE_DIR = CACHE_DIR / "details"
OUTPUT_DIR = SCRAPER_DIR / "output"
BOOKS_JSON = OUTPUT_DIR / "books.json"
ERRORS_JSON = OUTPUT_DIR / "errors.json"
RUN_REPORT_JSON = OUTPUT_DIR / "run-report.json"
CATALOGUE_PAGE_1_CACHE = CACHE_DIR / "catalogue-page-1.html"


def catalogue_page_cache_path(page_number: int) -> Path:
    return CACHE_DIR / f"catalogue-page-{page_number}.html"
