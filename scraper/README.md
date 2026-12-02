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

## Project layout

```text
.
├── README.md
├── requirements.txt
└── scraper/
    ├── README.md
    ├── .gitignore
    ├── __init__.py
    └── src/
        ├── __init__.py
        └── main.py
```

`scraper/cache/` will hold downloaded HTML and is ignored by Git via `scraper/.gitignore`. `scraper/output/` will hold JSON results and must **not** be ignored, because later sample JSON output will be committed.
