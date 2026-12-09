# WK6FRConnectLLMAPI

FlyRank Internship **Week 6** Backend AI Engineering assignment **BE-07 — Connect to an AI API**.

This repository extends the Week 5 polite scraper with a FastAPI service. The scraper remains a working CLI. The API is a sibling package and does not change scrape behavior.

## What POST /enrich will do

`POST /enrich` accepts a scraped book **title** and **description** and returns validated enrichment: a closed-list `category` (`fiction`, `nonfiction`, `other`), a one-sentence `summary`, `quality_flags`, `confidence`, and `needs_review`.

See [JOB-CARD.md](JOB-CARD.md) for the closed output contract and “must never” rules. Full scraper documentation lives in [scraper/README.md](scraper/README.md).

## Stage 2 status

The provider is **Anthropic**, using the official Python SDK and the Messages API. The model ID is read from `ANTHROPIC_MODEL` (not hard-coded). The real API key belongs in a **local `.env` only** and is never committed.

The system prompt lives in [prompts/enrich-v1.md](prompts/enrich-v1.md) (`PROMPT_VERSION: enrich-v1`). User `title` and `description` are JSON-encoded in a separate user message. They are never concatenated into the system prompt.

**Stub mode remains the safe default for development.** Set `LLM_STUB=1` for a deterministic schema-valid response with no network and no Anthropic client initialization.

Stage 2 is **not deployed**. SDK retries are **disabled** (`max_retries=0`) so a failed call does not silently spend extra quota. Timeout is 30 seconds. Repair retries, quarantine logging, rate limiting, and production hardening are **not** complete yet.

Real model testing must use **synthetic made-up book data only**. Do not send personal, employer, or confidential text.

## Install dependencies

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` locally if you need live calls. Do not put secrets in Git.

## Existing scraper (unchanged)

```bash
python -m scraper.src.main
python -m scraper.src.main --stage 5
python -m scraper.src.main --inject-failure
```

That command writes `scraper/output/books.json`, `scraper/output/errors.json`, and `scraper/output/run-report.json`.

## Start the API (stub, recommended)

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

If `LLM_STUB` is not `1` and `LLM_ENABLED` is not true, the endpoint returns HTTP **503** and does not call Anthropic.

## Tests

```bash
pytest
```
