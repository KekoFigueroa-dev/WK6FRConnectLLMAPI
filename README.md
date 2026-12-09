# WK6FRConnectLLMAPI

FlyRank Internship **Week 6** Backend AI Engineering assignment **BE-07 — Connect to an AI API**.

This repository extends the Week 5 polite scraper with a FastAPI service. The scraper remains a working CLI. The API is a sibling package and does not change scrape behavior.

## What POST /enrich will do

`POST /enrich` accepts a scraped book **title** and **description** and will eventually return validated AI enrichment: a closed-list `category` (`fiction`, `nonfiction`, `other`), a one-sentence `summary`, `quality_flags`, `confidence`, and `needs_review`.

**Stage 1 uses deterministic stub mode only.** There is no live model call, no Anthropic SDK, and no provider key in this repository. Set `LLM_STUB=1` to receive a schema-valid stub response. If stub mode is off, the endpoint returns HTTP 503.

See [JOB-CARD.md](JOB-CARD.md) for the closed output contract and “must never” rules. Full scraper documentation lives in [scraper/README.md](scraper/README.md).

## Install dependencies

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Copy `.env.example` if you want a local template. Do not put secrets in Git. This stage does not need a provider key.

## Existing scraper (unchanged)

```bash
python -m scraper.src.main
python -m scraper.src.main --stage 5
python -m scraper.src.main --inject-failure
```

That command writes `scraper/output/books.json`, `scraper/output/errors.json`, and `scraper/output/run-report.json`.

## Start the API

```bash
LLM_STUB=1 uvicorn api.app:app --reload --host 127.0.0.1 --port 8000
```

Health check (never calls a model):

```bash
curl -sS http://127.0.0.1:8000/health
```

Expected: `{"status":"ok"}`

## POST /enrich — valid stub request

Made-up book data only:

```bash
curl -sS -X POST http://127.0.0.1:8000/enrich \
  -H "Content-Type: application/json" \
  -d '{"title":"The River and the Road","description":"A made-up novel about two travelers who never reach the sea."}'
```

Example response (`LLM_STUB=1`):

```json
{
  "category": "fiction",
  "summary": "A deterministic one-sentence book summary generated in stub mode.",
  "quality_flags": [],
  "confidence": 0.85,
  "needs_review": false
}
```

## POST /enrich — invalid request

Missing `title` (must return HTTP **400** naming the field, not 422):

```bash
curl -sS -i -X POST http://127.0.0.1:8000/enrich \
  -H "Content-Type: application/json" \
  -d '{"description":"A made-up blurb with no title."}'
```

Example error body:

```json
{
  "error": "invalid_request",
  "field": "title",
  "message": "title: Field required"
}
```

Run tests:

```bash
pytest
```
