"""Parse catalogue HTML and discover the first three catalogue pages."""

from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from . import cache, config
from .http_client import fetch


def extract_product_urls(html: str, page_url: str) -> list[str]:
    return [item["product_url"] for item in extract_products(html, page_url)]


def extract_products(html: str, page_url: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    items: list[dict[str, str]] = []
    for anchor in soup.select("article.product_pod h3 a"):
        href = anchor.get("href")
        if not href:
            continue
        items.append(
            {
                "product_url": urljoin(page_url, href),
                "source_page": page_url,
            }
        )
    return items


def extract_next_url(html: str, page_url: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    next_anchor = soup.select_one("li.next a")
    if next_anchor is None:
        return None
    href = next_anchor.get("href")
    if not href:
        return None
    return urljoin(page_url, href)


def unique_preserve_order(urls: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for url in urls:
        if url in seen:
            continue
        seen.add(url)
        unique.append(url)
    return unique


def unique_products(items: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    unique: list[dict[str, str]] = []
    for item in items:
        url = item["product_url"]
        if url in seen:
            continue
        seen.add(url)
        unique.append(item)
    return unique


def get_html(url: str, cache_path: Path, stats: dict | None = None) -> bytes:
    if cache.exists(cache_path):
        body = cache.read_bytes(cache_path)
        if stats is not None:
            stats["cache_hits"] = stats.get("cache_hits", 0) + 1
        print(f"CACHE HIT path={cache.display_path(cache_path)} bytes={len(body)}")
        return body

    status, body = fetch(url, stats=stats)
    cache.write_bytes(cache_path, body)
    if stats is not None:
        stats["pages_fetched"] = stats.get("pages_fetched", 0) + 1
    print(f"FETCH url={url} status={status} bytes={len(body)}")
    return body


def discover_catalogue(
    max_pages: int = config.MAX_CATALOGUE_PAGES,
    stats: dict | None = None,
) -> tuple[int, int, list[dict[str, str]]]:
    page_url = config.CATALOGUE_PAGE_1_URL
    discovered: list[dict[str, str]] = []
    pages_processed = 0

    for page_number in range(1, max_pages + 1):
        cache_path = config.catalogue_page_cache_path(page_number)
        html_bytes = get_html(page_url, cache_path, stats=stats)
        html = html_bytes.decode("utf-8")
        discovered.extend(extract_products(html, page_url))
        pages_processed += 1

        if page_number == max_pages:
            break
        next_url = extract_next_url(html, page_url)
        if next_url is None:
            break
        page_url = next_url

    unique_items = unique_products(discovered)
    return pages_processed, len(discovered), unique_items
