# Stage 0 report — Week 6 BE-07 Connect to an AI API

This assignment is documented as **FlyRank Week 6** (backend AI engineering BE-07), even though the attached brief PDF uses a Week 7 label.

## Source repository

https://github.com/KekoFigueroa-dev/Week5PoliteScraperFR

## Destination repository

https://github.com/KekoFigueroa-dev/WK6FRConnectLLMAPI.git

The destination was empty. The Week 5 scraper was cloned into this workspace with its seven-commit history intact. `origin` was then pointed at the destination URL. History was not rewritten, squashed, or deleted. Nothing has been pushed.

## Current branch

`main` at `814ea653715d6c78930b3549c5a87659361b93a7`  
Latest subject: `Stage 6: publish scraper evidence`

## Existing commit count

**7 commits** (subjects, oldest first):

1. `Stage 0: classify scraping target`
2. `Stage 1: fetch and cache HTML`
3. `Stage 2: discover three catalogue pages`
4. `Stage 3: extract book details`
5. `Stage 4: validate normalized records`
6. `Stage 5: survive failures, report the run`
7. `Stage 6: publish scraper evidence`

## Existing commands

There is **no test suite** (`pytest` / `unittest` not present).

From the repository root (Python 3.10+ documented; local interpreter is Python 3.12.3):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m scraper.src.main
```

CLI (argparse in `scraper/src/main.py`):

- `python -m scraper.src.main` — full clean pipeline (same as Stage 5 without failure injection)
- `python -m scraper.src.main --stage 1` through `--stage 5` — checkpoints
- `python -m scraper.src.main --inject-failure` — append one fake 404 URL

Stage 0 did **not** run the scraper or hit the network. Safe local checks only: `python3 -m compileall scraper` succeeded. `--help` could not run because `beautifulsoup4` / `requests` are not installed in this workspace yet (import happens at module load). Dependencies were not installed in this stage.

## Existing project structure

```text
.
├── README.md
├── requirements.txt          # requests, beautifulsoup4, pydantic
├── STAGE-0-REPORT.md         # this file; untracked; not committed
└── scraper/
    ├── README.md
    ├── .gitignore            # cache/, .env, venv
    ├── __init__.py
    ├── cache/                # gitignored HTML (not present in this clone)
    ├── output/               # committed sample JSON
    │   ├── books.json        # 60 validated BookRecord objects
    │   ├── errors.json       # []
    │   └── run-report.json
    └── src/
        ├── main.py           # CLI entry
        ├── config.py         # constants and paths (no env vars)
        ├── http_client.py
        ├── cache.py
        ├── catalog.py
        ├── extract.py
        ├── normalize.py
        ├── models.py         # BookRecord Pydantic schema
        ├── pipeline.py
        └── report.py
```

Python expectation: **3.10+**.  
Web framework: **none** (no FastAPI, Flask, Django, or uvicorn).  
Environment variables: **none** (`os.environ` / dotenv not used).  
Logs directory: **none**. Cost/quarantine logs do not exist yet.  
Cache directory: `scraper/cache/` (gitignored; empty in this clone).  
Data directory: `scraper/output/` (committed evidence).

### Pipeline stages (Week 5)

fetch → extract → normalize → validate → store → report

1. Fetch and cache HTML (catalogue page 1).
2. Discover three catalogue pages (60 unique detail URLs).
3. Extract eight raw product-area fields per book.
4. Parse `price_gbp` and validate with Pydantic.
5. Isolate per-page failures, limited retry, run report.
6. Publish evidence / stranger-facing README.

### Input and output data shapes

There is no HTTP API. CLI has no JSON request body.

**Normalized stored book record** (`scraper/src/models.py` `BookRecord`, extra fields forbidden):

- `title` (non-empty string)
- `product_url` (HTTPS URL; identity)
- `price_text` (raw, e.g. `£51.77`)
- `price_gbp` (float)
- `availability_text`
- `rating_text` (e.g. `Three`)
- `description` (string or `null`)
- `source_page` (HTTPS URL)
- `fetched_at` (UTC aware datetime, serialized `YYYY-MM-DDTHH:MM:SSZ`)

**Run report** includes counts: `pages_fetched`, `cache_hits`, `valid_records`, `invalid_records`, `failed_pages`, `retries`, `run_mode`.

Future `POST /enrich` can accept one of these book records (or a subset: title + description) as the messy input.

## Recommended future integration point

The scraper package should stay a CLI pipeline. Do **not** start FastAPI inside `scraper/src/pipeline.py` or `scraper/src/main.py`.

Safest first API module (Stage 1, not this stage):

- New sibling package at repo root: `api/` (or `src/` if matching the brief’s layout)
- First file: `api/app.py` (FastAPI app factory) plus `api/routes/enrich.py` for `POST /enrich`
- Reuse `scraper.src.models.BookRecord` as the **input** contract
- Add later, still outside the scraper: `api/llm/` (schema, client, parse/repair), `prompts/`, `evals/`, `logs/`

Pydantic is already a dependency, so FastAPI can sit beside the scraper without changing scrape behavior.

## Risks or blockers

- Destination GitHub repo is empty; local `origin/main` still reflects the **cloned Week 5** tracking ref until the first approved push. Do not push until you approve.
- Workspace was not a Git repo, but it was not a fully empty directory: Cursor metadata `.cursor/` and `.claude/` were present. The clone was copied into this directory without deleting those folders and without nesting a second project root.
- No automated tests. No existing API, auth, rate limit, or env-based config.
- Running `python -m scraper.src.main --help` currently fails until Week 5 dependencies are installed. Installing those is fine later; Anthropic/FastAPI must not be added yet.
- User-Agent in `scraper/src/config.py` still names the Week 5 GitHub URL. Optional later documentation fix; not changed in Stage 0.
- Scraped `description` text is untrusted internet content (prompt-injection risk for later stages). Keep it in the user message, never the system prompt.
- No `.env` file exists. `.gitignore` at repo root and `scraper/.gitignore` both list `.env`.
- Secret scan of tracked files found **no API keys or credentials**. Hits on “secret” were book titles/descriptions in `scraper/output/books.json` only.
- Provider choice for later stages: this assignment’s product direction is Anthropic, while the attached PDF’s free lanes are OpenRouter/Ollama. Do not add a provider SDK or key in Stage 0.

## Recommended next stage

**Stage 1 — contract before the model:** `JOB-CARD.md`, FastAPI `POST /enrich`, Pydantic input/output schemas, `LLM_STUB=1`, no live provider call, `.env.example` with names only.

Do not add Anthropic, a real `.env` key, rate limiting, auth, or deployment in Stage 1 unless the written stage plan includes them after the stub endpoint exists.

## Confirmation

- No AI feature code was added.
- No FastAPI endpoint, rate limiter, auth, or deployment config was added.
- No provider SDK was installed.
- No Anthropic (or other) API key was created, requested, or stored.
- No `.env` file with secrets was created.
- `STAGE-0-REPORT.md` is not committed.
- Nothing was pushed to GitHub.
