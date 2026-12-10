"""FastAPI application: health check and POST /enrich."""

import sys
from pathlib import Path

from collections.abc import Awaitable, Callable

from dotenv import load_dotenv
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.responses import Response

from api.security.auth import configured_access_key, keys_match, provided_access_key, rate_limit_bucket
from api.security.rate_limit import limiter

# Load local .env if present. Never log secret values. Tests do not read .env.
if "pytest" not in sys.modules:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from api.routes.enrich import router as enrich_router

app = FastAPI(title="WK6 Connect LLM API", version="0.1.0")
app.include_router(enrich_router)

_UNAUTHORIZED = {"error": "unauthorized", "message": "Invalid API key."}
_RATE_LIMITED = {"error": "rate_limited", "message": "Too many requests. Try again later."}
_NOT_CONFIGURED = {"error": "configuration_error", "message": "Service is not configured."}


def _is_enrich_post(request: Request) -> bool:
    path = request.url.path.rstrip("/") or "/"
    return request.method == "POST" and path == "/enrich"


@app.middleware("http")
async def protect_enrich(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Auth then rate-limit POST /enrich before body validation or provider calls."""
    if not _is_enrich_post(request):
        return await call_next(request)

    expected = configured_access_key()
    if expected is None:
        return JSONResponse(status_code=503, content=_NOT_CONFIGURED)

    provided = provided_access_key(request.headers)
    if not keys_match(provided, expected):
        return JSONResponse(status_code=401, content=_UNAUTHORIZED)

    allowed, retry_after = limiter.check(rate_limit_bucket(provided))
    if not allowed:
        return JSONResponse(
            status_code=429,
            content=_RATE_LIMITED,
            headers={"Retry-After": str(retry_after)},
        )
    return await call_next(request)


def _first_offending_field(exc: RequestValidationError) -> tuple[str, str]:
    errors = exc.errors()
    if not errors:
        return "request", "Invalid request."
    first = errors[0]
    loc = first.get("loc") or ()
    field_parts = [str(part) for part in loc if part not in {"body", "query", "path"}]
    field = field_parts[0] if field_parts else "request"
    message = str(first.get("msg") or "Invalid value.")
    return field, message


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    field, message = _first_offending_field(exc)
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": "invalid_request",
            "field": field,
            "message": f"{field}: {message}",
        },
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
