# WK6FRConnectLLMAPI

A protected FastAPI service that enriches a scraped book record with validated AI-generated metadata.

## Live deployment

- **Live API:** https://wk6frconnectllmapi.onrender.com
- **Health:** https://wk6frconnectllmapi.onrender.com/health
- **Interactive docs:** https://wk6frconnectllmapi.onrender.com/docs
- **Source:** https://github.com/KekoFigueroa-dev/WK6FRConnectLLMAPI

`POST /enrich` requires an `X-API-Key` header. The reviewer key is shared privately and is **never** stored in this README.

## What it does

You send a book title and a short description. The service asks Anthropic to pick a closed category, write one sentence, and flag quality issues. The model’s answer is parsed and checked against a schema before anything is returned. If the JSON is invalid, the service asks the model to repair it once. If that still fails, the caller gets HTTP 422 and the raw output is quarantined instead of leaking to the client.

The closed contract is in [JOB-CARD.md](JOB-CARD.md). The system prompt is [prompts/enrich-v1.md](prompts/enrich-v1.md).

## Quick start

```bash
git clone https://github.com/KekoFigueroa-dev/WK6FRConnectLLMAPI.git
cd WK6FRConnectLLMAPI
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Put real secret values only in local `.env`. Then:

```bash
uvicorn api.app:app --host 127.0.0.1 --port 8000
```

Generate a local access key with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and store it as `API_ACCESS_KEY`. Never commit it.

## Environment variables

| Variable | Role |
| --- | --- |
| `ANTHROPIC_API_KEY` | Provider secret for Anthropic |
| `ANTHROPIC_MODEL` | Model id (not hard-coded) |
| `API_ACCESS_KEY` | Protects this API via `X-API-Key`; a **separate** secret from the Anthropic key |
| `LLM_ENABLED` | Kill switch; anything other than `true` / `1` / `yes` skips provider calls |
| `LLM_STUB` | `1` returns a deterministic local response with no Anthropic call |
| `RATE_LIMIT_MAX_REQUESTS` | Default `10` |
| `RATE_LIMIT_WINDOW_SECONDS` | Default `60` |

`.env.example` lists names only. `.env` is gitignored.

## API usage

Public health check:

```bash
curl -sS https://wk6frconnectllmapi.onrender.com/health
```

Protected enrich request (`YOUR_PRIVATE_API_ACCESS_KEY` is a placeholder and must never be committed):

```bash
curl -sS -X POST https://wk6frconnectllmapi.onrender.com/enrich \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_PRIVATE_API_ACCESS_KEY" \
  -d '{"title":"The River and the Road","description":"A fictional story about two travelers crossing a distant country."}'
```

Representative validated response:

```json
{
  "category": "fiction",
  "summary": "A deterministic one-sentence book summary generated in stub mode.",
  "quality_flags": [],
  "confidence": 0.85,
  "needs_review": false
}
```

Missing or invalid keys return HTTP **401**. Over the rate limit returns HTTP **429** with `Retry-After`. Invalid JSON bodies return HTTP **400** naming the field. If `API_ACCESS_KEY` is unset, `POST /enrich` fails closed with HTTP **503**.

## Processing flow

```text
request
  -> API key authentication
  -> rate limiting
  -> input validation
  -> stub or kill-switch check
  -> versioned prompt (enrich-v1)
  -> Anthropic request
  -> parse and schema validation
  -> one repair retry if needed
  -> quarantine and HTTP 422 on repeated failure
  -> validated JSON response
```

User title and description are JSON-encoded as the user message only. They are never concatenated into the system prompt.

## Reliability and security

- Pydantic validates input and output; extra output fields are rejected.
- Scraped text is untrusted. Prompt-injection strings are treated as input, not instructions.
- Anthropic timeout is **30 seconds**. SDK `max_retries=0`; the app retries at most **three** attempts per logical call.
- Retries apply only to timeouts, **429**, and **5xx**. **400, 401, and 403** are never retried. Numeric `Retry-After` is honored on 429.
- One schema repair attempt is allowed. A second failure returns **422** and one line in `logs/quarantine.jsonl`.
- Raw model output is never returned.
- `POST /enrich` is protected with `X-API-Key`. `GET /health` is public for Render.
- Rate limiting is in-memory: **10 requests / 60 seconds** per key, suitable for **one** Render instance.
- `LLM_ENABLED=false` disables provider calls without a deploy.
- Each provider attempt writes one JSON `llm_call` line to stdout (tokens, duration, repair count, outcome). No keys, request text, or raw model output.

## Evaluation

- **Date:** 2026-12-08
- **Prompt version:** enrich-v1
- **Score:** 7/8 (**87.5%**)
- **Failed case:** `case-04-nonfiction-history`
- **Failure:** controlled HTTP **422** after one repair attempt

The score is reported honestly. The failed case showed the validation and quarantine path instead of a crash or raw model text.

```bash
python -m evals.run_eval --url http://127.0.0.1:8000/enrich
```

Eight synthetic cases. The runner calls this API (not Anthropic directly) and sends `X-API-Key` from `API_ACCESS_KEY`. Live runs consume provider quota. Pytest mocks HTTP and does not run the live suite.

## Observability and cost

Verified live `llm_call` (`claude-haiku-5-5`, `enrich-v1`, repair_count 0, provider_attempt 1, outcome success):

- Input tokens: **1,039**
- Output tokens: **59**
- Duration: about **891–1,100 ms**

At 10,000 requests/day with the same usage and **no retries or repairs**:

- **10,390,000** input tokens/day
- **590,000** output tokens/day

Retries and repair calls increase usage above this projection.

USD is **pending** current Anthropic pricing for `claude-haiku-5-5`. Approximate daily cost when those prices are known:

`estimated daily USD = (10.39 × input price per million tokens) + (0.59 × output price per million tokens)`

That dollar figure is not complete until verified against the provider’s public pricing page.

## Deployment

Render Web Service:

- Build: `pip install -r requirements.txt`
- Start: `uvicorn api.app:app --host 0.0.0.0 --port $PORT`
- Health check: `/health`
- Secrets live in Render Environment settings, not Git
- `API_ACCESS_KEY` and `ANTHROPIC_API_KEY` are different secrets

## Repository structure

```text
api/
  app.py
  routes/
  llm/
  security/
prompts/
evals/
tests/
JOB-CARD.md
.env.example
README.md
```

The Week 5 scraper CLI remains at `scraper/` (`python -m scraper.src.main`). Tests: `pytest`.

## Limitations and next improvements

- The rate limiter is in-memory and not shared across multiple instances or workers.
- The evaluation set has eight cases.
- USD pricing depends on the provider’s current account rates.
- A later version could use Redis for distributed limits and grow the eval set for prompt regressions.
