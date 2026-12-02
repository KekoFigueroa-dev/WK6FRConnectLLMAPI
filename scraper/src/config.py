"""Stage 1 settings: catalogue page 1 URL, identity, timeout, and cache path."""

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

CACHE_DIR = SCRAPER_DIR / "cache"
CATALOGUE_PAGE_1_CACHE = CACHE_DIR / "catalogue-page-1.html"
