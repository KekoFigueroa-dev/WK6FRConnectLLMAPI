"""Local HTML cache: check, read, write, and deterministic detail paths."""

import hashlib
from pathlib import Path

from . import config


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(config.REPO_ROOT))
    except ValueError:
        return str(path)


def exists(path: Path) -> bool:
    return path.is_file()


def read_bytes(path: Path) -> bytes:
    return path.read_bytes()


def write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def detail_page_cache_path(url: str) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return config.DETAILS_CACHE_DIR / f"{digest}.html"
