"""Lead research — discover real companies, enrich them with sourced facts.

Phase 1 discovery: Firecrawl search over signal queries (funding, finance
hiring, channel growth). An LLM extracts candidate companies from the
results, each with the article/page that mentions them.

Phase 2 enrichment: scrape the company's own site and extract facts with
direct quotes. A fact is only stored with its source URL — no source, no fact.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import func

from core import db, llm
from core.config import settings
from integrations import firecrawl

log = logging.getLogger(__name__)

# Search queries that surface our three ICP signals + general fit.
DISCOVERY_QUERIES = [
    # raised money
    'e-commerce brand raises seed funding "Shopify" announcement',
    '"raises" OR "secured" funding DTC brand 2025 2026 press release',
    'pre-seed OR seed round ecommerce startup funding news',
    # hiring for finance / ops
    'e-commerce company hiring "bookkeeper" OR "accountant" OR "controller" job',
    'Shopify brand hiring "finance manager" OR "head of finance" careers',
    'ecommerce startup careers "accounting manager" opening',
    # growing into new channels
    'DTC brand launches wholesale OR Amazon OR retail stores announcement',
    'ecommerce brand expanding retail OR international markets news',
]

EXCLUDE_DOMAINS = {
    "techcrunch.com", "businesswire.com", "prnewswire.com", "linkedin.com",
    "crunchbase.com", "bloomberg.com", "forbes.com", "indeed.com", "glassdoor.com",
    "youtube.com", "facebook.com", "instagram.com", "twitter.com", "x.com",
    "medium.com", "substack.com", "reddit.com", "wikipedia.org", "github.com",
}

FACT_EXTRACTION_PROMPT = """You are a research analyst. Below is the text of a company's
website page, followed by its URL. Extract factual statements about the company
that matter for selling them bookkeeping services.

Only include facts DIRECTLY supported by the page text. For each fact, copy a
short verbatim quote (max 25 words) from the page that proves it.

Look especially for: what they sell and where; Shopify/Amazon/own-site channels;
employee count or team size; revenue scale hints; plans to grow (new channels,
countries, stores); hiring for finance/accounting/ops roles; recent funding;
the founder's name / who runs finance.

Respond ONLY with JSON:
{{"facts": [{{"fact": "...", "quote": "..."}}],
  "company_name": "...",
  "contact_person": {{"name": "...", "title": ""}} or null,
  "signal_categories": ["raised_money", "hiring_finance", "new_channels"] or []}}

Page URL: {url}
Page text:
{markdown}"""


def _domain_from_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host.replace("www.", "")


def _llm_json(messages: list[dict]) -> dict:
    """chat_json with a retry — extraction prompts are strict JSON."""
    for attempt in range(2):
        try:
            return llm.chat_json(messages)
        except Exception as e:  # noqa: BLE001
            log.warning(f"LLM JSON parse failed (attempt {attempt + 1}): {e}")
    return {}


def discover_companies(limit: int | None = None) -> list[dict]:
    """Phase 1: search → extract candidate companies with evidence links.

    Returns [{name, website, evidence_url, evidence_quote, query}] deduped by domain.
    """
    limit = limit or settings.leadgen_target_company_count
    candidates: dict[str, dict] = {}

    for query in DISCOVERY_QUERIES:
        if len(candidates) >= limit:
            break
        try:
            results = firecrawl.search(query, limit=8)
        except firecrawl.FirecrawlError as e:
            log.warning(f"search failed: {e}")
            continue
        if not results:
            continue
        # feed compact search results to the LLM for candidate extraction
        digest = "\n".join(
            f"- title: {r['title']}\n  url: {r['url']}\n  snippet: {r['description'][:400]}"
            for r in results
        )
        extraction = _llm_json([
            {"role": "system", "content":
                "You extract real companies from search results. Respond ONLY with JSON."},
            {"role": "user", "content":
                'From these search results, list actual COMPANIES (not news sites, not '
                'aggregators, not LinkedIn/Crunchbase pages) that look like US e-commerce '
                'or DTC brands selling physical products online. Skip anything that is a '
                'publisher, service provider or agency. For each: the company name, its '
                'own website (best guess domain from the result or snippet), the result '
                'URL that mentions it, and a short quote from that snippet about them.\n'
                'Respond ONLY with JSON: {"companies": [{"name": "...", "website": '
                '"https://...", "evidence_url": "...", "evidence_quote": "..."}]}\n\n'
                f"Search results:\n{digest}"},
        ])
        for c in extraction.get("companies", []):
            website = (c.get("website") or "").strip()
            domain = _domain_from_url(website) if website else ""
            if not domain or domain in EXCLUDE_DOMAINS or not re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", domain):
                continue
            if domain not in candidates:
                candidates[domain] = {
                    "name": (c.get("name") or domain).strip(),
                    "website": f"https://{domain}",
                    "evidence_url": c.get("evidence_url") or "",
                    "evidence_quote": c.get("evidence_quote") or "",
                    "query": query,
                }

    log.info(f"Discovery: {len(candidates)} unique candidate companies")
    return list(candidates.values())[:limit]


def research_company(candidate: dict) -> db.Lead | None:
    """Phase 2: scrape the company's site, extract sourced facts, store a Lead."""
    domain = _domain_from_url(candidate["website"])
    existing = (
        db.Session().query(db.Lead).filter(func.lower(db.Lead.domain) == domain).first()
    )
    if existing:
        return existing  # already researched

    facts: list[dict] = []
    company_name = candidate["name"]
    contact_person = None

    pages_to_scrape = [candidate["website"], f"{candidate['website']}/about"]
    seen_urls: set[str] = set()
    for url in pages_to_scrape:
        if url in seen_urls:
            continue
        seen_urls.add(url)
        page = firecrawl.scrape_with_retry(url)
        if not page or len(page.get("markdown", "")) < 80:
            continue
        if not page["title"] and not page["markdown"]:
            continue
        extraction = _llm_json([
            {"role": "system", "content": "You extract facts from web pages. Respond ONLY with JSON."},
            {"role": "user", "content": FACT_EXTRACTION_PROMPT.format(
                url=url, markdown=page["markdown"][:9000])},
        ])
        if extraction.get("company_name"):
            company_name = extraction["company_name"]
        if extraction.get("contact_person", None):
            contact_person = extraction["contact_person"]
        for f in extraction.get("facts", []):
            fact = (f.get("fact") or "").strip()
            quote = (f.get("quote") or "").strip()
            if not fact or not quote:
                continue
            facts.append({
                "fact": fact,
                "quote": quote,
                "source_url": url,
                "source_title": page["title"] or url,
                "collected_at": datetime.now(timezone.utc).isoformat(),
            })

    if not facts:
        log.warning(f"No facts extracted for {domain} — skipping (fact rule: no source, no fact)")
        return None

    with db.Session() as s:
        lead = db.Lead(
            name=company_name,
            domain=domain,
            website_url=candidate["website"],
            contact_name=(contact_person or {}).get("name"),
            contact_title=(contact_person or {}).get("title"),
            source_of_truth=candidate.get("evidence_url") or candidate.get("query"),
            facts_json=json.dumps(facts),
            status="researched",
        )
        s.add(lead)
        s.commit()
        s.refresh(lead)
        db.log_agent_event(
            "research", lead_id=lead.id,
            summary=f"Researched {company_name}: {len(facts)} facts from {len(seen_urls)} pages",
            detail={"facts": [f["fact"] for f in facts]},
        )
        return lead


def run_discovery_pipeline(target: int | None = None) -> list[db.Lead]:
    """Full run: discover candidates, research each, return created leads."""
    target = target or settings.leadgen_target_company_count
    candidates = discover_companies(target + 10)  # buffer for extraction misses
    created: list[db.Lead] = []
    for i, cand in enumerate(candidates):
        if len(created) >= target:
            break
        log.info(f"Researching {i + 1}/{len(candidates)}: {cand['website']}")
        lead = research_company(cand)
        if lead:
            created.append(lead)
    log.info(f"Pipeline done: {len(created)} leads researched")
    return created
