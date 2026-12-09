"""One JSON object per actual provider attempt, written to stdout."""

from __future__ import annotations

import json
import sys
from typing import Any


def emit_llm_call_log(record: dict[str, Any]) -> None:
    """Write one JSON line to stdout so Uvicorn surfaces it without logger setup."""
    sys.stdout.write(json.dumps(record, ensure_ascii=False) + "\n")
    sys.stdout.flush()
