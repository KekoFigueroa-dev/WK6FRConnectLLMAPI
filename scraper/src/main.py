"""Entry point: fetch catalogue page 1 once, then reuse the local cache."""

from pathlib import Path

from . import cache, config
from .http_client import fetch


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(config.REPO_ROOT))
    except ValueError:
        return str(path)


def main() -> None:
    url = config.CATALOGUE_PAGE_1_URL
    cache_path = config.CATALOGUE_PAGE_1_CACHE

    if cache.exists(cache_path):
        body = cache.read_bytes(cache_path)
        print(f"CACHE HIT path={_display_path(cache_path)} bytes={len(body)}")
        return

    status, body = fetch(url)
    cache.write_bytes(cache_path, body)
    print(f"FETCH url={url} status={status} bytes={len(body)}")


if __name__ == "__main__":
    main()
