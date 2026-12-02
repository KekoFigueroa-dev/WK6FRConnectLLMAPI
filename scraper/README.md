# Week5PoliteScraperFR

FlyRank Internship Week 5 Backend AI Engineering assignment **A9 — The Polite Scraper** (Python lane).

This project is a small, polite, deterministic pipeline:

**fetch → extract → normalize → validate → store → report**

It downloads the first three catalogue pages of [Books to Scrape](https://books.toscrape.com/), discovers 60 unique book detail URLs, caches HTML locally, extracts product-area fields, parses `price_gbp`, validates records with Pydantic, and writes JSON evidence. It is intentionally scoped to this sandbox. Stretch goals (browser automation, AI enrichment, CSV, dashboards, concurrency) are not included.

## Quick start

From the **repository root**:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m scraper.src.main
```

On Windows (Command Prompt):

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m scraper.src.main
```

The no-argument command runs the **complete clean pipeline** (same as `--stage 5` without failure injection). It writes:

- `scraper/output/books.json` — 60 validated records
- `scraper/output/errors.json` — validation errors (`[]` on a clean run)
- `scraper/output/run-report.json` — counts, cache/fetch stats, and any failed pages

Cached HTML under `scraper/cache/` is reused when present, so a second run should not refetch the site.

## Target classification

- **Target:** [https://books.toscrape.com/](https://books.toscrape.com/)
- **Books to Scrape** is an explicit practice sandbox for learning scraping, not a production store.
- **Scope:** first three catalogue pages only (20 books each).
- **Expected discovery:** 60 unique book detail pages.
- The core assignment does **not** use Quotes to Scrape or any other site.

Robots check (performed once):

- URL: [https://books.toscrape.com/robots.txt](https://books.toscrape.com/robots.txt)
- Result: **HTTP 404 Not Found**
- Recorded as: **no robots file found**

A missing `robots.txt` is not treated as permission by itself. This target is appropriate because Books to Scrape identifies itself as a scraping sandbox.

I will not reuse this code on another site without checking its rules and terms first.

## Python lane and dependencies

Requires **Python 3.10+**.

| Package | Role |
| --- | --- |
| `requests` | HTTP GET with User-Agent and timeout |
| `beautifulsoup4` (`BeautifulSoup`) | HTML parsing |
| `pydantic` | Record schema validation |

Standard library: `json`, `pathlib`, `datetime`, `time`, `hashlib`, `argparse`, `urllib.parse`, `re`.

See `requirements.txt` at the repository root.

## Politeness rules

Every **real** HTTP request:

- Sends identifying User-Agent: `FlyRankInternship-A9/1.0 (+https://github.com/KekoFigueroa-dev/Week5PoliteScraperFR)`
- Uses a **10-second** timeout
- Checks the status code before parsing (HTTP 200 required to cache and extract)
- Waits at least **500 ms** between real requests
- Reads cached files during development (no wait, no network)
- Retries a **timeout** or **5xx** response **once** after a short delay
- Does **not** retry **404** or **403**
- Does **not** dump full HTML to the terminal

## Pipeline stages

| Stage | What was implemented |
| --- | --- |
| **0** Classify scraping target | README, gitignore, requirements, and a runnable package scaffold with no HTTP. |
| **1** Fetch and cache HTML | One GET of catalogue page 1, saved to `scraper/cache/catalogue-page-1.html`, reused on later runs. |
| **2** Discover three catalogue pages | Parse product pods and follow `li.next a` with `urljoin` until 60 unique URLs. |
| **3** Extract book details | Cache each detail page (SHA-256 filename) and extract eight raw fields from the product area. |
| **4** Validate normalized records | Parse `price_gbp`, validate with Pydantic, rewrite `books.json` and `errors.json`. |
| **5** Survive failures and report the run | Isolate per-page failures, limited retry, `--inject-failure`, and `run-report.json`. |
| **6** Publish scraper evidence | Default command runs the full pipeline; this README is the stranger-facing runbook. |

Checkpoint commands:

```bash
python -m scraper.src.main --stage 1
python -m scraper.src.main --stage 2
python -m scraper.src.main --stage 3
python -m scraper.src.main --stage 4
python -m scraper.src.main --stage 5
python -m scraper.src.main
```

## Record schema

Raw fields (never invented; missing description is `null`):

| Field | Meaning |
| --- | --- |
| `title` | `div.product_main h1` |
| `product_url` | Canonical absolute HTTPS detail URL (record identity) |
| `price_text` | Visible price, for example `£51.77` |
| `availability_text` | Stock text from `div.product_main .availability` |
| `rating_text` | Star-rating class word, for example `Three` |
| `description` | `#product_description + p`, or `null` if absent |
| `source_page` | Catalogue page that discovered the book |
| `fetched_at` | UTC ISO-8601 timestamp |

Normalized field kept beside the raw price:

| Field | Meaning |
| --- | --- |
| `price_gbp` | Numeric parse of `price_text` (`£51.77` → `51.77`) |

`price_text` is retained so a reviewer can check the source string against the number. Pydantic rejects empty required strings, non-HTTPS URLs, invalid prices, extra fields, and naive timestamps.

## Idempotent reruns

`product_url` is the identity. Duplicates are dropped before storage. Each run **rewrites** `books.json`, `errors.json`, and `run-report.json` instead of appending. A second run still yields **60** unique records, not 120. `fetched_at` may change because it records when the record was built; the checkpoint is the stable count and unique URLs.

## Failure injection

Normal runs never add the fake URL.

```bash
python -m scraper.src.main --inject-failure
```

(or `python -m scraper.src.main --stage 5 --inject-failure`)

This appends `https://books.toscrape.com/catalogue/not-a-real-book-for-stage-5/index.html`, which returns **404**. The process still finishes with **60** good books. The fake URL is **not** stored in `books.json`. `run-report.json` shows `failed_pages: 1` and lists the URL. HTTP 404 is not retried.

## Example `run-report.json`

From a clean cached run:

```json
{
  "started_at": "2026-12-02T04:26:31Z",
  "duration_seconds": 0.86,
  "pages_fetched": 0,
  "cache_hits": 63,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 0,
  "failed_page_urls": [],
  "failure_reasons": [],
  "catalogue_pages": 3,
  "discovered_urls": 60,
  "unique_urls": 60,
  "detail_pages": 60,
  "retries": 0,
  "run_mode": "clean",
  "report_path": "scraper/output/run-report.json"
}
```

`cache_hits` of 63 is three catalogue pages plus 60 details. `pages_fetched` counts successful HTTP 200 responses only.

## Honest limitation

The parser is tightly coupled to Books to Scrape markup (`article.product_pod`, `div.product_main`, `#product_description + p`). A layout change on that sandbox, or any other website, would break extraction. The scraper does not render JavaScript, does not paginate beyond page 3, and does not recover from persistent 4xx on real book URLs except by skipping that page in Stage 5.

## Why no browser was needed

The required data is already present in the HTML returned by the server, so browser automation would add cost without helping the core task.

## Ethics

- Use an official API when one exists.
- Never bypass logins, paywalls, or blocks.
- Collect only what is needed.
- This scraper is intentionally scoped to the Books to Scrape sandbox and is not a general-purpose crawler.

I will not reuse this code on another site without checking its rules and terms first.

## Project layout

```text
.
├── README.md
├── requirements.txt
└── scraper/
    ├── README.md
    ├── .gitignore
    ├── __init__.py
    ├── cache/                 # gitignored HTML
    ├── output/                # committed sample JSON
    │   ├── books.json
    │   ├── errors.json
    │   └── run-report.json
    └── src/
        ├── main.py
        ├── config.py
        ├── http_client.py
        ├── cache.py
        ├── catalog.py
        ├── extract.py
        ├── normalize.py
        ├── models.py
        ├── pipeline.py
        └── report.py
```
