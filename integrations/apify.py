"""Apify client — the research backend.

Two actors do all the work:
  - apify/google-search-scraper  → discovery (organic results with URLs)
  - apify/website-content-crawler → enrichment (batch-crawls many company
    pages in ONE run and returns text per URL)

Runs use the async run API with polling (a crawl of dozens of pages can
take minutes; run-sync would gamble on a single long request).
"""
from __future__ import annotations

import logging
import time
from typing import Any

import requests

from core.config import settings

log = logging.getLogger(__name__)

API_BASE = "https://api.apify.com/v2"
SEARCH_ACTOR = "apify/google-search-scraper"
CRAWL_ACTOR = "apify/website-content-crawler"


class ApifyError(RuntimeError):
    pass


def is_configured() -> bool:
    return bool(settings.apify_api_token)


def _token() -> str:
    if not settings.apify_api_token:
        raise ApifyError("APIFY_API_TOKEN missing — add it to .env")
    return settings.apify_api_token


def _run_actor(actor_id: str, run_input: dict, timeout_s: int = 420) -> list[dict]:
    """Start an actor run and poll until it finishes. Returns dataset items."""
    resp = requests.post(
        f"{API_BASE}/acts/{actor_id}/runs",
        params={"token": _token()},
        json=run_input,
        timeout=60,
    )
    if resp.status_code not in (200, 201):
        raise ApifyError(f"Apify run start {resp.status_code}: {resp.text[:300]}")
    run = resp.json().get("data", {})
    run_id = run.get("id")
    if not run_id:
        raise ApifyError("Apify run start returned no run id")

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        status_resp = requests.get(
            f"{API_BASE}/runs/{run_id}", params={"token": _token()}, timeout=30)
        if status_resp.status_code != 200:
            raise ApifyError(f"Apify run status {status_resp.status_code}")
        run = status_resp.json().get("data", {})
        status = run.get("status")
        if status == "SUCCEEDED":
            break
        if status in ("FAILED", "ABORTED", "TIMED-OUT"):
            raise ApifyError(f"Apify actor run {status}: {run.get('statusMessage', '')[:300]}")
        time.sleep(3)
    else:
        raise ApifyError(f"Apify actor run timed out after {timeout_s}s")

    dataset_id = run.get("defaultDatasetId")
    items_resp = requests.get(
        f"{API_BASE}/datasets/{dataset_id}/items", params={"token": _token()},
        timeout=60,
    )
    if items_resp.status_code != 200:
        raise ApifyError(f"Apify dataset fetch {items_resp.status_code}")
    return items_resp.json()


def search(query: str, limit: int = 8) -> list[dict]:
    """One organic search query. Returns [{title, url, description}].

    Runs its own actor invocation; callers should batch queries into
    search_many() to save credits when they can.
    """
    return search_many([query], per_query_limit=limit)[0]


def search_many(queries: list[str], per_query_limit: int = 8) -> list[list[dict]]:
    """Several queries in ONE actor run → one billable run, less credit burned.

    Returns a list of result-lists, aligned with the input queries.
    """
    run_input = {
        "queries": queries,
        "maxPages": 1,
        "resultsPerPage": per_query_limit,
    }
    items = _run_actor(SEARCH_ACTOR, run_input)

    buckets: list[list[dict]] = [[] for _ in queries]
    q_lookup = {}
    for q in queries:
        q_lookup[q.lower()] = q
    for item in items:
        # actor output variants: some versions emit one item per query with
        # nested organicResults, some emit flat rows with searchQuery
        if "organicResults" in item and isinstance(item["organicResults"], list):
            matched = _match_bucket(item.get("searchQuery"), queries, buckets)
            for r in item["organicResults"][:per_query_limit]:
                matched.append({
                    "title": r.get("title") or "",
                    "url": r.get("url") or "",
                    "description": r.get("description") or "",
                })
        else:
            matched = _match_bucket(item.get("searchQuery") or item.get("query"), queries, buckets)
            matched.append({
                "title": item.get("title") or "",
                "url": item.get("url") or "",
                "description": item.get("description") or "",
            })
    return buckets


def _match_bucket(search_query: str | None, queries: list[str], buckets: list[list]) -> list[dict]:
    if not search_query:
        return buckets[0] if len(buckets) == 1 else []
    sq = search_query.lower()
    for i, q in enumerate(queries):
        if q.lower() in sq or sq in q.lower():
            return buckets[i]
    return buckets[0] if len(buckets) == 1 else []


def scrape_many(urls: list[str], max_pages: int = 100) -> dict[str, dict]:
    """Batch-crawl pages in ONE actor run.

    Returns {url: {url, title, markdown}} for pages that produced text.
    """
    if not urls:
        return {}
    run_input = {
        "startUrls": [{"url": u} for u in urls],
        "maxCrawlPages": max(max_pages, len(urls)),
        "maxCrawlDepth": 0,          # exactly these pages, nothing deeper
        "maxRequestRetries": 2,
        "crawlerType": "playwright:firefox",
        "saveMarkdown": True,
    }
    items = _run_actor(CRAWL_ACTOR, run_input, timeout_s=600)

    pages: dict[str, dict] = {}
    for item in items:
        url = item.get("url") or ""
        text = item.get("text") or item.get("markdown") or ""
        if not url or len(text) < 80:
            continue
        pages[url] = {
            "url": url,
            "title": (item.get("metadata", {}) or {}).get("title") or item.get("title") or url,
            "markdown": text[:20000],
        }
    return pages
