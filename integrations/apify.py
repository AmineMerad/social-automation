"""Apify client — the research backend.

Two actors do all the work (schemas verified against the store, 2026-12):
  - apify/google-search-scraper  → discovery (organic results with URLs).
    Input: `queries` is a NEWLINE-SEPARATED STRING; output: one dataset
    item per SERP page with searchQuery.term + organicResults[].
    Pricing: pay-per-event, ~$1.80 per 1,000 result pages.
  - apify/website-content-crawler → enrichment (batch-crawls many company
    pages in ONE run and returns text/markdown per URL). Pay-per-compute,
    ~$0.2-$5 per 1,000 pages depending on crawler type.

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


def get_usage() -> dict:
    """Your real Apify credit consumption — the honest budget number.

    Returns {usage_usd, limit_usd, remaining_usd, cycle_end} or raises.
    """
    resp = requests.get(
        f"{API_BASE}/users/me/limits", params={"token": _token()}, timeout=30)
    if resp.status_code != 200:
        raise ApifyError(f"Apify usage fetch {resp.status_code}: {resp.text[:200]}")
    data = resp.json().get("data", {})
    usage = data.get("current", {}).get("monthlyUsageUsd", 0)
    limit = data.get("limits", {}).get("maxMonthlyUsageUsd", 0)
    cycle = data.get("monthlyUsageCycle", {})
    return {
        "usage_usd": round(float(usage or 0), 2),
        "limit_usd": round(float(limit or 0), 2),
        "remaining_usd": round(float(limit or 0) - float(usage or 0), 2),
        "cycle_end": cycle.get("endAt"),
    }


def is_configured() -> bool:
    return bool(settings.apify_api_token)


def _token() -> str:
    if not settings.apify_api_token:
        raise ApifyError("APIFY_API_TOKEN missing — add it to .env")
    return settings.apify_api_token


def _run_actor(actor_id: str, run_input: dict, timeout_s: int = 420) -> list[dict]:
    """Start an actor run and poll until it finishes. Returns dataset items."""
    # named actor IDs use the tilde form in URLs: apify~actor-name
    url_actor_id = actor_id.replace("/", "~")
    resp = requests.post(
        f"{API_BASE}/acts/{url_actor_id}/runs",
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
            f"{API_BASE}/actor-runs/{run_id}", params={"token": _token()}, timeout=30)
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


def search(query: str, limit: int = 10) -> list[dict]:
    """One organic search query. Returns [{title, url, description}].

    Runs its own actor invocation; callers should batch queries into
    search_many() to save credits when they can.
    """
    return search_many([query], per_query_limit=limit)[0]


def search_many(queries: list[str], per_query_limit: int = 10) -> list[list[dict]]:
    """Several queries in ONE actor run → one billable run, less credit burned.

    Input schema: `queries` is a newline-separated STRING; `maxPagesPerQuery`
    1 → one SERP page per query; `resultsPerPage` min 10.
    Output: one dataset item per SERP page:
      {"searchQuery": {"term": "..."}, "organicResults": [{title, url, description}]}
    Returns a list of result-lists, aligned with the input queries.
    """
    per_query_limit = max(10, min(per_query_limit, 100))
    run_input = {
        "queries": "\n".join(queries),
        "maxPagesPerQuery": 1,
        "resultsPerPage": per_query_limit,
        "countryCode": "us",
        "languageCode": "en",
        "maxConcurrency": 5,
    }
    items = _run_actor(SEARCH_ACTOR, run_input)

    buckets: list[list[dict]] = [[] for _ in queries]
    for item in items:
        # searchQuery is an object with .term (string fallback for safety)
        sq = item.get("searchQuery")
        term = sq.get("term") if isinstance(sq, dict) else sq
        results = item.get("organicResults") or []
        if results:
            bucket = _match_bucket(term, queries, buckets)
            for r in results:
                bucket.append({
                    "title": r.get("title") or "",
                    "url": r.get("url") or "",
                    "description": r.get("description") or "",
                })
        elif item.get("url"):
            # flat-row fallback (some export views emit one row per result)
            bucket = _match_bucket(term, queries, buckets)
            bucket.append({
                "title": item.get("title") or "",
                "url": item.get("url") or "",
                "description": item.get("description") or "",
            })
    return buckets


def _match_bucket(search_query: str | None, queries: list[str], buckets: list[list]) -> list[dict]:
    if not search_query:
        return buckets[0] if len(buckets) == 1 else []
    sq = str(search_query).lower()
    for i, q in enumerate(queries):
        if q.lower() in sq or sq in q.lower():
            return buckets[i]
    return buckets[0] if len(buckets) == 1 else []


def scrape_many(urls: list[str], max_pages: int = 100) -> dict[str, dict]:
    """Batch-crawl pages in ONE actor run.

    Strategy: the adaptive crawler is fast and cheap but times out on slow
    JS-heavy sites (the run still reports SUCCEEDED with zero pages). So:
    adaptive first, then a Firefox-browser retry for exactly the URLs that
    yielded nothing — the expensive path only where it's needed.

    Input schema: startUrls as [{url}]; maxCrawlDepth 0 = exactly these
    pages. Output items: {url, text, markdown, metadata:{title}}.
    Returns {url: {url, title, markdown}} for pages that produced text.
    """
    if not urls:
        return {}
    base_input = {
        "startUrls": [{"url": u} for u in urls],
        "maxCrawlDepth": 0,               # exactly these pages, nothing deeper
        "maxCrawlPages": max(max_pages, len(urls)),
        "saveMarkdown": True,
        "maxRequestRetries": 2,
    }

    pages: dict[str, dict] = {}
    # pass 1: adaptive (cheap)
    adaptive = dict(base_input, crawlerType="playwright:adaptive")
    for item in _parse_crawl_items(_run_actor(CRAWL_ACTOR, adaptive, timeout_s=600)):
        pages[item["url"]] = item
    missing = [u for u in urls if u not in pages]

    # pass 2: full browser retry for the pages adaptive couldn't load
    if missing:
        log.warning(f"Adaptive crawl missed {len(missing)}/{len(urls)} pages "
                    f"(slow/blocked sites) — retrying with playwright:firefox: {missing[:5]}")
        firefox = dict(base_input, crawlerType="playwright:firefox", startUrls=[{"url": u} for u in missing])
        for item in _parse_crawl_items(_run_actor(CRAWL_ACTOR, firefox, timeout_s=900)):
            pages[item["url"]] = item

    if len(pages) < len(urls):
        log.warning(f"Crawl yielded text for {len(pages)}/{len(urls)} pages; "
                    f"no content: {[u for u in urls if u not in pages][:5]}")
    return pages


def _parse_crawl_items(items: list[dict]) -> list[dict]:
    out = []
    for item in items:
        url = item.get("url") or ""
        text = item.get("markdown") or item.get("text") or ""
        if not url or len(text) < 80:
            continue
        out.append({
            "url": url,
            "title": (item.get("metadata", {}) or {}).get("title") or url,
            "markdown": text[:20000],
        })
    return out
