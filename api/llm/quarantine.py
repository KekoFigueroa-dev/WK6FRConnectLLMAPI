"""Append failed-repair records to logs/quarantine.jsonl. Never expose this to callers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
QUARANTINE_PATH = _REPO_ROOT / "logs" / "quarantine.jsonl"


def write_quarantine_record(record: dict[str, Any], path: Path | None = None) -> None:
    """Write exactly one JSON line. Creates the logs directory if needed."""
    target = path or QUARANTINE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
