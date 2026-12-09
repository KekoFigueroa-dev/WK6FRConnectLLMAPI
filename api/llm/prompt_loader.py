"""Load the versioned enrich prompt from disk. Do not embed it in the route."""

from pathlib import Path

PROMPT_VERSION = "enrich-v1"
PROMPT_FILENAME = f"{PROMPT_VERSION}.md"

_REPO_ROOT = Path(__file__).resolve().parents[2]
PROMPT_PATH = _REPO_ROOT / "prompts" / PROMPT_FILENAME


def load_system_prompt() -> str:
    """Return the enrich-v1 system specification from prompts/enrich-v1.md."""
    return PROMPT_PATH.read_text(encoding="utf-8")
