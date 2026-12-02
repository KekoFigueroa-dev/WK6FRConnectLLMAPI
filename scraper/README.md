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

## Stage 3 — Extract the raw records

Stage 3 uses the 60 unique book URLs discovered from the first three catalogue pages. It does not hardcode those URLs.

Each detail page is fetched with the same User-Agent, timeout, status check, and 500 ms delay between real requests. HTML is stored under `scraper/cache/details/`. The filename is the SHA-256 hash of the absolute product URL plus `.html`, so the same URL always maps to the same cache file. Cached development runs do not contact the site again.

Each page produces one in-memory raw record with these eight fields:

| Field | Meaning |
| --- | --- |
| `title` | `div.product_main h1` |
| `product_url` | Canonical absolute detail URL |
| `price_text` | `div.product_main .price_color` |
| `availability_text` | `div.product_main .availability` |
| `rating_text` | Rating class on `div.product_main p.star-rating` (for example `Three`) |
| `description` | `#product_description + p`, or `null` if missing |
| `source_page` | Catalogue page URL that discovered the book |
| `fetched_at` | UTC ISO-8601 timestamp |

Selectors target the product area, not arbitrary whole-document text. Missing required fields raise a clear extraction error. A missing description is stored as `null`; replacement text is never invented. `price_gbp`, schema validation, and JSON output files are not part of Stage 3.

Checkpoint from the repository root:

```bash
python3 -m scraper.src.main --stage 3
python3 -m scraper.src.main --stage 3
```

Expected first-run behavior: catalogue pages are cache hits, 60 detail pages are fetched and cached, one sample raw record is printed as JSON, then:

```text
detail_pages=60
```

Expected second-run behavior: catalogue and detail pages are cache hits, the same sample record shape is printed, then `detail_pages=60` again.

## Stage 4 — Normalize, validate, and store

Stage 4 keeps every raw field and adds a numeric **`price_gbp`**. Text such as `£51.77` is parsed for the first number (whitespace and commas allowed). `price_text` is left unchanged so a reviewer can see both the source string and the parsed amount.

Pydantic validates each finished record before it is written. The schema requires non-empty strings for `title`, `price_text`, `availability_text`, and `rating_text`; HTTPS `product_url` and `source_page`; numeric `price_gbp`; optional `description` (`null` when missing); and a timezone-aware UTC `fetched_at`. Extra fields are rejected.

Invalid records never enter `books.json`. They go to `errors.json` with `product_url`, a reason, and the original record. A clean Books to Scrape run writes an empty list there; invalid rows are not invented.

`product_url` is the record identity. Duplicates are dropped before validation, preserving first-seen catalogue order. Each run **rewrites** the output files rather than appending, so a second run still has 60 records, not 120.

Output paths:

- `scraper/output/books.json`
- `scraper/output/errors.json`

Checkpoint from the repository root:

```bash
python3 -m scraper.src.main --stage 4
```

Expected counts:

```text
catalogue_pages=3
discovered=60
unique_urls=60
detail_pages=60
valid_records=60
invalid_records=0
books_path=scraper/output/books.json
errors_path=scraper/output/errors.json
```

A second run should reuse cached HTML (no detail FETCH) and still write exactly 60 validated records.

## Stage 5 — Survive failures and report the run

One broken detail page must not stop the other 59 books. Each detail URL is handled independently: cache or fetch, extract, then validate. Successful records are kept even when another page fails.

**Failed pages** are fetch or extraction problems (for example HTTP 404). **Invalid records** are schema or normalization problems. Only valid records go in `books.json`. Validation errors go in `errors.json`. Fetch/extraction failures are listed in `run-report.json` (`failed_pages`, `failed_page_urls`, `failure_reasons`).

Retries: **one** extra attempt after a short wait, still using the 500 ms politeness delay, only for timeouts and HTTP 5xx. HTTP **404** and **403** are never retried.

Clean run:

```bash
python3 -m scraper.src.main --stage 5
```

Expected: 60 valid records, `failed_pages=0`, `books.json` still 60 records, `scraper/output/run-report.json` written.

Failure-injection run (one fake Books to Scrape URL that returns 404; not used in a normal run):

```bash
python3 -m scraper.src.main --stage 5 --inject-failure
```

Expected: process still finishes, `books.json` still has the 60 good records, the fake URL is not stored as a book, `failed_pages=1`, `failed_page_urls` contains `https://books.toscrape.com/catalogue/not-a-real-book-for-stage-5/index.html`, and a concise `FAILED ... status=404` line is printed (no HTML dump).

`run-report.json` includes at least `started_at`, `duration_seconds`, `pages_fetched`, `cache_hits`, `valid_records`, `invalid_records`, `failed_pages`, and `failed_page_urls`. Cache hits are not counted as network fetches. The report is written even when one page fails.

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
    │   ├── catalogue-page-3.html
    │   └── details/
    └── src/
        ├── __init__.py
        ├── cache.py
        ├── catalog.py
        ├── config.py
        ├── extract.py
        ├── http_client.py
        ├── main.py
        ├── models.py
        ├── normalize.py
        ├── pipeline.py
        └── report.py
    └── output/
        ├── books.json
        ├── errors.json
        └── run-report.json
```

`scraper/cache/` holds downloaded HTML and is ignored by Git. `scraper/output/` is **not** ignored; sample JSON from a clean run is committed.
