# Week5PoliteScraperFR

Polite, deterministic scraper for the FlyRank Internship Week 5 assignment **A9 — The Polite Scraper**.

This is the Python-lane implementation. It is intentionally limited to a public scraping sandbox and does not fetch pages yet in Stage 0.

## Target classification

- Site: [https://books.toscrape.com/](https://books.toscrape.com/)
- Practice sandbox name: **Books to Scrape**
- Core assignment uses this site only

Books to Scrape is a safe practice sandbox because it is explicitly provided for learning and validating web-scraping technologies. It is not a production storefront. This project will not be pointed at any other website.

## Scope

- Process **only the first three catalogue pages**
- Discover **60 unique book detail URLs** (20 books per catalogue page)
- Fetch each detail page politely, cache HTML locally, extract fields, normalize price, validate records, and write JSON output

Later stages implement fetch, discovery, extraction, validation, and reporting. Stage 0 does **not** request the site.

## Planned fields

Raw fields from each product detail page:

| Field | Meaning |
| --- | --- |
| `title` | Book title from the product area |
| `product_url` | Canonical absolute detail URL |
| `price_text` | Price as shown on the page (for example `£51.77`) |
| `availability_text` | Stock text from the product area |
| `rating_text` | Star rating word (for example `Three`) |
| `description` | Product description, or `null` if missing |
| `source_page` | Catalogue page URL that discovered the book |
| `fetched_at` | UTC ISO-8601 timestamp |

Normalized field kept beside the raw values:

| Field | Meaning |
| --- | --- |
| `price_gbp` | Numeric price parsed from `price_text` (for example `51.77`) |

Missing text is never invented. A missing description is stored as `null`.

## Robots check

A robots check was performed once:

- URL: [https://books.toscrape.com/robots.txt](https://books.toscrape.com/robots.txt)
- Result: **HTTP 404 Not Found**
- Recorded as: **no robots file found**

A missing `robots.txt` is not treated as permission by itself. This target is appropriate because Books to Scrape explicitly identifies itself as a scraping sandbox.

I will not reuse this code on another site without checking its rules and terms first.

## Python setup

Requires Python 3.10+. Run these commands from the **repository root**.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows (Command Prompt):

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run command

From the repository root:

```bash
python3 -m scraper.src.main
```

## Stage 0 checkpoint

Expected output is a short scaffold message. No HTML is fetched. No cache files are created.

## Stage 1 — Fetch once, cache once

Stage 1 downloads **only** the first catalogue page and stores the response body locally. Later runs read that file instead of contacting the site.

- URL: `https://books.toscrape.com/catalogue/page-1.html`
- Cache path: `scraper/cache/catalogue-page-1.html` (ignored by Git)
- User-Agent: `FlyRankInternship-A9/1.0 (+https://github.com/KekoFigueroa-dev/Week5PoliteScraperFR)`
- Timeout: 10 seconds
- Success: HTTP 200 only
- Paths are resolved from this package, not from the terminal’s current directory

**FETCH** means there was no cache file, so the scraper made one HTTP request, checked status 200, wrote the body as bytes, and printed the URL, status, and byte size. It does not print the HTML.

**CACHE HIT** means `scraper/cache/catalogue-page-1.html` already exists, so the scraper reads that file, prints the path and byte size, and does **not** make an HTTP request or wait. Cached development runs do not contact the site again.

Checkpoint from the repository root (delete the cache file first if you need a fresh FETCH):

```bash
rm -f scraper/cache/catalogue-page-1.html
python3 -m scraper.src.main
python3 -m scraper.src.main
```

Expected first run:

```text
FETCH url=https://books.toscrape.com/catalogue/page-1.html status=200 bytes=<number>
```

Expected second run:

```text
CACHE HIT path=scraper/cache/catalogue-page-1.html bytes=<same-or-equivalent-number>
```

Default no-argument behavior remains Stage 1:

```bash
python3 -m scraper.src.main
python3 -m scraper.src.main --stage 1
```

## Stage 2 — Discover three catalogue pages

Stage 2 follows the catalogue’s own **next** links to process **exactly three** catalogue pages. It does not hardcode the 60 book URLs and does not continue to page 4.

- Start: `https://books.toscrape.com/catalogue/page-1.html`
- Book links: `article.product_pod h3 a` (product area only)
- Next page: `li.next a`
- Relative URLs are resolved with `urllib.parse.urljoin`
- Duplicate product URLs are removed while preserving first-seen order
- Cache files: `scraper/cache/catalogue-page-1.html`, `catalogue-page-2.html`, `catalogue-page-3.html`
- Cached pages are read locally; those runs do not contact the site
- Real HTTP requests still use the identifying User-Agent, a 10-second timeout, and wait at least 500 ms between network requests

Checkpoint from the repository root:

```bash
python3 -m scraper.src.main --stage 2
python3 -m scraper.src.main --stage 2
```

Expected counts on both runs:

```text
catalogue_pages=3
discovered=60
unique_urls=60
```

On a first Stage 2 run after Stage 1, page 1 is typically a cache hit and pages 2 and 3 are fetched. A second Stage 2 run should cache-hit all three catalogue pages.

Book detail fetching, field extraction, and validation are not implemented yet.

## Project layout

```text
.
├── README.md
├── requirements.txt
└── scraper/
    ├── README.md
    ├── .gitignore
    ├── __init__.py
    ├── cache/
    │   ├── catalogue-page-1.html
    │   ├── catalogue-page-2.html
    │   └── catalogue-page-3.html
    └── src/
        ├── __init__.py
        ├── cache.py
        ├── catalog.py
        ├── config.py
        ├── http_client.py
        └── main.py
```

`scraper/cache/` holds downloaded HTML and is ignored by Git via `scraper/.gitignore`. Sample JSON output is not part of Stage 2.
