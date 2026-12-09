"""FastAPI application: health check and POST /enrich."""

import sys
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

# Load local .env if present. Never log secret values. Tests do not read .env.
if "pytest" not in sys.modules:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from api.routes.enrich import router as enrich_router

app = FastAPI(title="WK6 Connect LLM API", version="0.1.0")
app.include_router(enrich_router)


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
