"""One JSON object per actual provider attempt. No secrets, inputs, or raw output."""

from __future__ import annotations

import json
import logging
from typing import Any

LOGGER = logging.getLogger("wk6.llm")


def emit_llm_call_log(record: dict[str, Any]) -> None:
    LOGGER.info(json.dumps(record, ensure_ascii=False))
