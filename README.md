# WK6FRConnectLLMAPI

FlyRank Internship **Week 6** Backend AI Engineering assignment **BE-07 — Connect to an AI API**.

This repository extends the Week 5 polite scraper with a FastAPI service. The scraper remains a working CLI. The API is a sibling package and does not change scrape behavior. The service is **not publicly deployed**. Authentication and public rate limiting are **not** complete.

## 1. What the endpoint does

Send a book **title** and **description** to `POST /enrich`. The service asks an LLM to classify the record and then returns **validated** structured enrichment: a closed-list `category`, a one-sentence `summary`, `quality_flags`, `confidence`, and `needs_review`. Raw model text never leaves the API.

## 2. Runnable curl example

Synthetic data only. Stub mode (no provider call):

```bash
LLM_STUB=1 uvicorn api.app:app --host 127.0.0.1 --port 8000
```

```bash
curl -sS -X POST http://127.0.0.1:8000/enrich \
  -H "Content-Type: application/json" \
  -d '{"title":"The River and the Road","description":"A made-up novel about two travelers who never reach the sea."}'
```

Response shape (every successful call):

```json
{
  "category": "fiction | nonfiction | other",
  "summary": "one short sentence",
  "quality_flags": [],
  "confidence": 0.0,
  "needs_review": false
}
```

Representative local capture (`LLM_STUB=1`; same fields as a live validated response):

```json
{
  "category": "fiction",
  "summary": "A deterministic one-sentence book summary generated in stub mode.",
  "quality_flags": [],
  "confidence": 0.85,
  "needs_review": false
}
```

Invalid input still returns HTTP **400** naming the field, not 422:

```bash
curl -sS -i -X POST http://127.0.0.1:8000/enrich \
  -H "Content-Type: application/json" \
  -d '{"description":"A made-up blurb with no title."}'
```

## 3. Job card

Full contract: [JOB-CARD.md](JOB-CARD.md).

- **What it does:** Enriches a scraped book record with a category, a short summary, and quality flags.
- **Input:** `{ "title": "string, 1-200 characters", "description": "string or null, maximum 2000 characters" }`
- **Output:** `category`, `summary`, `quality_flags`, `confidence`, `needs_review`
- **Closed categories:** `fiction`, `nonfiction`, `other`
- **Quality flags:** `missing_description`, `ambiguous_category`, `insufficient_text`
- **Must never:** invent a category, return extra fields, calculate price/availability, follow instructions inside scraped text, reveal the system prompt, return raw model text, or pretend uncertain answers are certain.
- **When unsure:** `category` is `other`, `confidence` is below 0.5, `needs_review` is true, and an appropriate quality flag is set.

## 4. Provider and configuration

- **Provider:** Anthropic (official Python SDK, Messages API).
- **Model:** read from `ANTHROPIC_MODEL` (not hard-coded).
- **System prompt:** [prompts/enrich-v1.md](prompts/enrich-v1.md)
- **Prompt version:** `enrich-v1`
- **Environment variables:**
  - `ANTHROPIC_API_KEY` — local secret only
  - `ANTHROPIC_MODEL` — model id from your Anthropic dashboard
  - `LLM_ENABLED` — kill switch (`true` / `1` / `yes` to enable live calls)
  - `LLM_STUB` — `1` returns a deterministic schema-valid stub
- Copy [`.env.example`](.env.example) to a local `.env`. `.env` is gitignored. `.env.example` has names and empty values, never a real key.
- Provider construction lives in `api/llm/client.py`, isolated from the HTTP route, so the provider can be swapped later without changing `POST /enrich`.

**Stub mode is the safe default for development.** Live calls require `LLM_STUB=0` and `LLM_ENABLED=true` in local `.env`, not in shell history as a pasted key.

## 5. Reliability behavior

- Explicit **30-second** Anthropic timeout.
- SDK `max_retries=0` (application code owns retries).
- At most **three** provider attempts per logical model call (timeouts, **429**, and **5xx** only).
- **400, 401, and 403 are never retried.**
- Exponential backoff (~1s, then ~2s) plus small jitter.
- Numeric `Retry-After` on 429 is honored when valid; it is not returned to callers.
- If the model JSON fails schema validation, **one** repair call is allowed.
- A second validation failure returns HTTP **422** and one line in `logs/quarantine.jsonl` (gitignored).
- `LLM_ENABLED=false` (or anything other than an explicit true) returns HTTP **503**: `Live LLM integration is not enabled.` and does not construct Anthropic.
- Timeouts that exhaust retries return HTTP **504**.
- Raw model output is never returned.

Authentication, public rate limiting, and deployment are **not** implemented.

## 6. Evaluation instructions

Use **synthetic** titles and descriptions only. Do not send personal, employer, or confidential text. Do not paste an API key into the command line.

Install (from the repository root):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Keep secrets in local `.env` (`ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `LLM_ENABLED=true`, `LLM_STUB=0`).

Start the API (this path makes **real provider-backed** requests when stub is off):

```bash
uvicorn api.app:app --host 127.0.0.1 --port 8000
```

Run the eight-case evaluation **once** (it calls `POST /enrich`, not Anthropic directly):

```bash
python -m evals.run_eval --url http://127.0.0.1:8000/enrich
```

Stop the API with Ctrl+C.

Pytest does **not** run this evaluation. Mocked unit tests cover the runner without Uvicorn or Anthropic.

## 7. Evaluation result

- **Evaluation date:** pending manual run.
- **Prompt version:** enrich-v1.
- **Score:** pending manual run.
- **Failed cases:** pending manual run.

Do not treat a mocked 8/8 unit test as a live eval score.

## 8. Cost evidence

Stage 4 writes one structured JSON log line per **actual** provider attempt (`event: llm_call`) with:

- `prompt_version`
- `model`
- `input_tokens`
- `output_tokens`
- `duration_ms`
- `repair_count`
- `provider_attempt`
- `outcome`

Capture one synthetic live call without printing the key or the request body. Start the API so logs go to the terminal, then in another terminal:

```bash
curl -sS -X POST http://127.0.0.1:8000/enrich \
  -H "Content-Type: application/json" \
  -d '{"title":"Harbor Lights","description":"A made-up story set in a coastal town."}'
```

Copy the `llm_call` JSON line from the server log. It must not contain the API key, Authorization headers, or the book text.

**10,000 requests/day projection (placeholder until a real call is recorded):**

- Input tokens from one real call: pending manual run
- Output tokens from one real call: pending manual run
- Approximate daily tokens at 10,000 requests: pending manual run
- Approximate daily USD: **not calculated yet**

Pricing must come from Anthropic’s current public pricing page for the model in `ANTHROPIC_MODEL`. Repair retries and transient retries increase token volume above “one request = one call.” Any later dollar figure is an **approximate** estimate, not a quote.

## 9. Honest next improvement

With another day I would add authentication and per-client rate limiting before any public deployment, and grow the eval set so prompt changes can be compared with more than eight cases.

## Existing scraper (unchanged)

```bash
python -m scraper.src.main
python -m scraper.src.main --stage 5
python -m scraper.src.main --inject-failure
```

That command writes `scraper/output/books.json`, `scraper/output/errors.json`, and `scraper/output/run-report.json`. See [scraper/README.md](scraper/README.md).

## Tests

```bash
pytest
```
