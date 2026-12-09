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

The service is **not deployed**. Authentication, public rate limiting, and production security are **not** complete.

Real model testing must use **synthetic made-up book data only**. Do not send personal, employer, or confidential text.

## Stage 3 — untrusted model output

A model answer is untrusted input. `POST /enrich` never returns raw model text.

1. Parse the model text (plain JSON, Markdown fences, or JSON with nearby text).
2. Validate it with the Pydantic `EnrichResponse` schema (closed category and flags; extra fields rejected).
3. If parse or validation fails, make **exactly one** repair call with the same `enrich-v1` system prompt, the original JSON user payload, the rejected assistant text, and a repair instruction that includes the validation error.
4. If the repair validates, return HTTP **200** and only the public `EnrichResponse` fields.
5. If the repair still fails, return HTTP **422** with a generic message and append one JSON line to `logs/quarantine.jsonl` (gitignored). The quarantine line is for operators; it is not part of the API response.

Tests mock the provider and do not spend API quota.

## Stage 4 — production-shaped reliability

The Anthropic client uses an **explicit 30-second timeout**. The SDK’s built-in retries are **disabled** (`max_retries=0`). Application code retries **at most three total attempts** per logical model call (the initial attempt plus two retries).

Retries apply only to **timeouts**, **HTTP 429**, and **HTTP 5xx**. **HTTP 400, 401, and 403 are never retried.** Backoff is exponential (about 1s, then 2s) plus small jitter. For 429, a valid numeric `Retry-After` header is used instead of that calculated delay. Retry-After values are not exposed to API callers.

Each **actual** provider attempt emits one structured JSON log line (`event: llm_call`) with `prompt_version`, `model`, token counts, `duration_ms`, `repair_count`, `provider_attempt`, and `outcome`. Failed attempts log null tokens when usage is missing. Logs do not include keys, headers, prompts, or raw model text.

`LLM_ENABLED=false` (or any value that is not an explicit true) skips Anthropic entirely and returns HTTP **503**: `Live LLM integration is not enabled.` Timeout exhaustion returns HTTP **504**. Other exhausted or non-retryable provider failures return a controlled HTTP **503**. Stage 3 still allows exactly one schema repair call after a usable-but-invalid model response.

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
