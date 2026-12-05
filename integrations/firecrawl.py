"""Firecrawl client — web search + page scrape.

Used for lead discovery and enrichment. Every fact we store must carry the
source URL it came from, so scrape results keep their url alongside markdown.
"""
from __future__ import annotations

import logging
import time
from typing import Any

import requests

from core.config import settings

log = logging.getLogger(__name__)


class FirecrawlError(RuntimeError):
    pass


def _headers() -> dict:
    if not settings.firecrawl_api_key:
        raise FirecrawlError("FIRECRAWL_API_KEY missing — add it to .env")
    return {
        "Authorization": f"Bearer {settings.firecrawl_api_key}",
        "Content-Type": "application/json",
    }


def search(query: str, limit: int = 8, timeout: int = 30) -> list[dict]:
    """Web search. Returns [{title, url, description, markdown?}]."""
    resp = requests.post(
        f"{settings.firecrawl_base_url}/search",
        headers=_headers(),
        json={"query": query, "limit": limit},
        timeout=timeout,
    )
    if resp.status_code == 429:
        raise FirecrawlError("Firecrawl rate limited (429) — free tier is ~10 req/min")
    if resp.status_code != 200:
        raise FirecrawlError(f"Firecrawl search {resp.status_code}: {resp.text[:300]}")
    data = resp.json().get("data", [])
    results = []
    for item in data:
        results.append({
            "title": item.get("title") or "",
            "url": item.get("url") or "",
            "description": item.get("description") or item.get("snippet") or "",
            "markdown": (item.get("markdown") or "")[:6000],
        })
    return results


def scrape(url: str, timeout: int = 45, only_main: bool = True) -> dict:
    """Scrape one page to markdown. Returns {url, title, markdown}."""
    resp = requests.post(
        f"{settings.firecrawl_base_url}/scrape",
        headers=_headers(),
        json={
            "url": url,
            "formats": ["markdown"],
            "onlyMainContent": only_main,
        },
        timeout=timeout,
    )
    if resp.status_code == 429:
        raise FirecrawlError("Firecrawl rate limited (429)")
    if resp.status_code != 200:
        raise FirecrawlError(f"Firecrawl scrape {resp.status_code} for {url}: {resp.text[:300]}")
    doc = resp.json().get("data", {}) or {}
    return {
        "url": url,
        "title": doc.get("metadata", {}).get("title") or "",
        "markdown": doc.get("markdown") or "",
    }


def scrape_with_retry(url: str, attempts: int = 3, base_wait: float = 4.0) -> dict | None:
    """Scrape with backoff for the free-tier rate limit. None if all fail."""
    for i in range(attempts):
        try:
            return scrape(url)
        except FirecrawlError as e:
            if "429" in str(e) and i < attempts - 1:
                wait = base_wait * (i + 1)
                log.warning(f"Rate limited on {url}, waiting {wait}s")
                time.sleep(wait)
                continue
            log.warning(f"Scrape failed for {url}: {e}")
            return None
    return None
