"""Lead research — discover real companies, enrich them with sourced facts.

Phase 1 discovery: web search over signal queries (funding, finance
hiring, channel growth). An LLM extracts candidate companies from the
results, each with the page that mentions them.

Phase 2 enrichment: batch-scrape the companies' own sites (one crawl run
for all candidates on the Apify backend), extract facts with direct
quotes. A fact is only stored with its source URL — no source, no fact.

Backends (`RESEARCH_BACKEND`):
  apify     — default. Google Search Scraper + Website Content Crawler,
              batched into few actor runs.
  firecrawl — fallback: /search + per-page scrape.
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
from core import ledgerwise  # noqa: F401 — context import keeps prompts consistent
from integrations import apify, firecrawl

log = logging.getLogger(__name__)

# Search queries that surface our three ICP signals + general fit.
# Plain Google-friendly phrasing — over-ORed queries return almost nothing.
DISCOVERY_QUERIES = [
    # raised money
    "Shopify brand raises seed funding",
    "DTC brand funding announcement million",
    "ecommerce startup raises pre-seed round",
    # hiring for finance / ops
    "ecommerce brand hiring bookkeeper",
    "Shopify brand careers controller",
    "DTC company hiring finance manager",
    # growing into new channels
    "DTC brand launches wholesale announcement",
    "ecommerce brand expanding into retail stores",
    # listicle surfaces — these articles name dozens of qualifying brands
    "best DTC brands to watch",
    "top ecommerce brands list",
    "fast growing Shopify brands",
]

# Signals that a result URL belongs to the company itself, not a publisher.
OWN_SITE_HINT_RE = re.compile(
    r"(/careers|/jobs|/about|/press|/blog|/news|/company|we-?raised|"
    r"hiring|is hiring|we raised|seed round|series a\b)",
    re.I,
)
# Companies talk about themselves in first person; publishers never do.
FIRST_PERSON_RE = re.compile(
    r"\b(we (?:raised|are hiring|'?re hiring|just raised|launch|launched|opened|"
    r"are excited)|we'?re (?:hiring|thrilled|excited|growing)|join (?:our|us)|"
    r"our team|our story|our mission)\b",
    re.I,
)

# Listicle pages are goldmines: one article names dozens of qualifying brands.
LISTICLE_TITLE_RE = re.compile(
    r"\b(top|best)\s+\d*\s*(?:e-?commerce|dtc|shopify|d2c)\b|"
    r"\b\d+\s+(?:e-?commerce|dtc|shopify)\s+(?:brands?|startups?|companies)\b|"
    r"(?:e-?commerce|dtc)\s+(?:brands?|startups?)\s+to\s+(?:watch|follow|know)\b|"
    r"fastest\s+growing\s+(?:e-?commerce|dtc)",
    re.I,
)

# Size hints that scream "bigger than our $1-10M ICP" — reject at discovery,
# before they cost a crawl or a qualification round.
SIZE_HINT_RE = re.compile(
    r"\b(?:IPO|went public|publicly traded|billion(?:-dollar)?|Fortune 500|"
    r"1,?000\+? employees|multinational|household name)\b",
    re.I,
)

ARTICLE_MINING_PROMPT = """You are mining a "top e-commerce brands" style article for
LEDGERWISE sales leads. Ledgerwise sells monthly bookkeeping to US e-commerce
brands doing roughly $1M-$10M yearly revenue with 5-50 employees.

List EVERY distinct brand mentioned in the article that sells physical
products online (DTC, Shopify, Amazon). For each brand give its website if
the article states it, otherwise your best guess from the brand name.
Skip: marketplaces (Amazon, Etsy), service providers/agencies, enterprise
retailers, brands described as public/billion-dollar/global giants, and
the publisher itself.

Respond ONLY with JSON:
{{"brands": [{{"name": "...", "website": "https://...", "quote": "how the article describes them (max 20 words)"}}]}}

Article text:
{markdown}"""

EXCLUDE_DOMAINS = {
    "techcrunch.com", "businesswire.com", "prnewswire.com", "linkedin.com",
    "crunchbase.com", "bloomberg.com", "forbes.com", "indeed.com", "glassdoor.com",
    "youtube.com", "facebook.com", "instagram.com", "twitter.com", "x.com",
    "medium.com", "substack.com", "reddit.com", "wikipedia.org", "github.com",
    "news.google.com", "apple.news",
    # job boards
    "ziprecruiter.com", "getonbrd.com", "weworkremotely.com", "remoteok.com",
    "builtin.com", "angel.co", "wellfound.com", "upwork.com", "fiverr.com",
    # ATS / recruiting platforms — company hiring pages hosted here are
    # applicants' portals, not the company's own site
    "peopleforce.io", "workday.com", "myworkdayjobs.com", "greenhouse.io",
    "lever.co", "smartrecruiters.com", "ashbyhq.com", "bamboohr.com",
    "recruitee.com", "jobvite.com", "teamtailor.com", "personio.de",
    "workable.com", "jazzhr.com", "applytojob.com", "paylocity.com",
    "governmentjobs.com", "neuvoo.ca", "talent.com", "jooble.org",
    # platforms and marketplaces — not e-commerce brands
    "shopify.com", "bigcartel.com", "squarespace.com", "wix.com",
    "woocommerce.com", "etsy.com", "amazon.com", "ebay.com", "walmart.com",
}

# Aggregators/feeds come in under many domains — these prefixes are never brands.
NON_BRAND_PREFIXES = ("news.", "feeds.", "rss.", "press.", "amp.", "ge.", "www.",
                      "jobs.", "careers.", "blog.", "careers-", "jobs-")


def _is_excluded_domain(domain: str) -> bool:
    """Suffix match handles subdomains: ge.linkedin.com → linkedin.com excluded."""
    if domain in EXCLUDE_DOMAINS:
        return True
    return any(domain.endswith("." + d) for d in EXCLUDE_DOMAINS)

FACT_EXTRACTION_PROMPT = """You are a research analyst. Below is the text of a company's
website page, followed by its URL. Extract factual statements about the company
that matter for selling them bookkeeping services.

Only include facts DIRECTLY supported by the page text. For each fact, copy a
short verbatim quote (max 25 words) from the page that proves it.

STRICT exclusions — do NOT extract anything about the website or page itself:
no 404/missing-page notices, no redirect/geo messages, no cookie banners,
no "JavaScript is required" text, no navigation or boilerplate. If the page
is an error page or has no real company content, return zero facts.
Every fact must be about the company's business, channels, team, hiring,
funding or growth plans.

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

DISCOVERY_EXTRACTION_PROMPT = """You extract real companies from search results.
Respond ONLY with JSON.

The results include news articles and "top startups" listicles — mine them:
each company mentioned is a candidate, not just the headline subject. List up
to {target} distinct companies that look like US e-commerce or DTC brands
selling physical products online (Shopify, Amazon, their own site). Skip
publishers, service providers, agencies, and the listicle sites themselves.
For each: the company name, its own website (fix broken schemes like
"httpshttps://" — output one clean URL; make a best guess from the company
name if needed), the result URL that mentions it, and a short quote from
that snippet about them.

Respond ONLY with JSON:
{{"companies": [{{"name": "...", "website": "https://...", "evidence_url": "...", "evidence_quote": "..."}}]}}

Search results:
{digest}"""


def _domain_from_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host.replace("www.", "")


def _llm_json(messages: list[dict]) -> dict:
    """chat_json with a retry — extraction prompts are strict JSON.

    Never silent: a parse failure logs the raw output so a bad extraction
    is diagnosable instead of just yielding zero candidates.
    """
    for attempt in range(2):
        try:
            return llm.chat_json(messages)
        except Exception as e:  # noqa: BLE001
            raw = getattr(e, "llm_raw_output", "")
            log.warning(f"LLM JSON parse failed (attempt {attempt + 1}): {e} "
                        f"raw output tail: {str(raw)[-300:]}")
    return {}


# ── backend dispatch ─────────────────────────────────────────────────

def _search(queries: list[str], per_query_limit: int = 8) -> list[list[dict]]:
    if settings.research_backend == "apify":
        return apify.search_many(queries, per_query_limit=per_query_limit)
    return [firecrawl.search(q, limit=per_query_limit) for q in queries]


def _scrape_pages(urls: list[str]) -> dict[str, dict]:
    """{url: {url, title, markdown}} for every page that yielded text."""
    if not urls:
        return {}
    if settings.research_backend == "apify":
        return apify.scrape_many(urls)
    pages = {}
    for url in urls:
        page = firecrawl.scrape_with_retry(url)
        if page and len(page.get("markdown", "")) >= 80:
            pages[url] = page
    return pages


# ── phase 1: discovery ───────────────────────────────────────────────

def _is_plausible_brand(candidate: dict) -> bool:
    """Size-hint filter: reject candidates whose evidence screams >$1-10M ICP."""
    haystack = f"{candidate.get('name', '')} {candidate.get('evidence_quote', '')}"
    if SIZE_HINT_RE.search(haystack):
        return False
    # Ledgerwise sells to US brands; non-US TLDs are out of the ICP
    domain = candidate.get("domain", "")
    return not domain.endswith(NON_US_TLDS)


NON_US_TLDS = (".uk", ".co.uk", ".eu", ".de", ".fr", ".it", ".es", ".nl",
               ".com.au", ".co.nz", ".co.jp", ".ca", ".ch", ".se", ".dk")


def _clean_website(raw: str) -> str:
    """Fix common LLM URL malformations: doubled schemes, missing scheme."""
    url = (raw or "").strip().strip('"')
    url = re.sub(r"^(https?:?/+)+(https?://)?", "https://", url, flags=re.I)
    if not url.startswith("http"):
        url = f"https://{url}"
    return url


def _mine_listicles(result_sets: list[list[dict]], candidates: dict[str, dict],
                    limit: int) -> int:
    """Crawl listicle articles and extract every named brand as a candidate.

    The search surfaces "Top N e-commerce brands" articles; each names
    dozens of qualifying brands that titles/snippets alone never reveal.
    Returns the number of NEW candidates added.
    """
    before = len(candidates)
    article_urls = []
    for results in result_sets:
        for r in results:
            url = r.get("url") or ""
            title = r.get("title") or ""
            domain = _domain_from_url(url)
            if not url or not domain:
                continue
            if _is_excluded_domain(domain) or domain.startswith(NON_BRAND_PREFIXES):
                continue
            if any(c["domain"] == domain for c in candidates.values()):
                continue  # the brand's own site — already a candidate
            if LISTICLE_TITLE_RE.search(title) or LISTICLE_TITLE_RE.search(r.get("description", "")):
                article_urls.append(url)

    article_urls = list(dict.fromkeys(article_urls))[:5]  # cap crawl spend
    if not article_urls:
        log.info("Listicle mining: no listicle articles found in results")
        return 0

    log.info(f"Listicle mining: crawling {len(article_urls)} articles")
    scraped = _scrape_pages(article_urls)
    added = 0
    for url in article_urls:
        page = scraped.get(url)
        if not page:
            continue
        extraction = _llm_json([
            {"role": "system", "content": "You mine articles for brand names. Respond ONLY with JSON."},
            {"role": "user", "content": ARTICLE_MINING_PROMPT.format(
                markdown=page["markdown"][:14000])},
        ])
        for b in extraction.get("brands", []):
            website = _clean_website(b.get("website"))
            domain = _domain_from_url(website)
            if not domain or _is_excluded_domain(domain) or not re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", domain):
                continue
            if domain in candidates:
                continue
            cand = {
                "name": (b.get("name") or domain).strip(),
                "website": f"https://{domain}",
                "domain": domain,
                "evidence_url": url,
                "evidence_quote": (b.get("quote") or "")[:200],
                "query": "listicle",
            }
            if _is_plausible_brand(cand):
                candidates[domain] = cand
                added += 1
                if len(candidates) >= limit:
                    return added
    log.info(f"Listicle mining: +{added} candidates from {len(scraped)} articles")
    return added


def discover_companies(limit: int | None = None) -> list[dict]:
    """Search → extract candidate companies with evidence links.

    Returns [{name, website, domain, evidence_url, evidence_quote}] deduped by domain.
    """
    limit = limit or settings.leadgen_target_company_count
    queries = DISCOVERY_QUERIES[: max(4, min(len(DISCOVERY_QUERIES), limit // 3 + 2))]
    try:
        result_sets = _search(queries, per_query_limit=20)
    except (apify.ApifyError, firecrawl.FirecrawlError) as e:
        raise RuntimeError(f"Research backend ({settings.research_backend}) search failed: {e}") from e

    digest = "\n".join(
        f"- title: {r['title']}\n  url: {r['url']}\n  snippet: {r['description'][:400]}"
        for results in result_sets for r in results if r.get("url")
    )
    if not digest:
        log.warning("Search returned no results for any discovery query")
        return []

    extraction = _llm_json([
        {"role": "system", "content": "You extract real companies from search results. Respond ONLY with JSON."},
        {"role": "user", "content": DISCOVERY_EXTRACTION_PROMPT.format(
            digest=digest[:14000], target=limit)},
    ])

    candidates: dict[str, dict] = {}

    # Pass A — deterministic: a result hosted on a non-publisher domain that
    # smells like the company's own site (careers page, press release) IS a
    # candidate. No LLM variance involved; the fact-extraction stage later
    # discards false positives that yield no facts.
    for results in result_sets:
        for r in results:
            url = r.get("url") or ""
            domain = _domain_from_url(url)
            if not domain or _is_excluded_domain(domain) or not re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", domain):
                continue
            if domain.startswith(NON_BRAND_PREFIXES):
                continue
            haystack = f"{r.get('title', '')} {r.get('description', '')} {url}"
            has_own_site_hint = bool(OWN_SITE_HINT_RE.search(haystack))
            is_first_person = bool(FIRST_PERSON_RE.search(haystack))
            is_careers_url = bool(re.search(r"\.(?:com|io|co|net|org)/?(careers|jobs)\b", url, re.I))
            # a publisher hosting a funding article is not the company:
            # require the page to talk in the company's own voice, or to be
            # a careers/jobs path on the company's domain
            if has_own_site_hint and (is_first_person or is_careers_url) and domain not in candidates:
                name = (r.get("title") or domain).split("|")[0].split("–")[0].strip() or domain
                if name.lower() in ("careers", "jobs", "home", "about us", "work with us"):
                    continue  # generic title on an infra domain — not a brand
                cand = {
                    "name": name,
                    "website": f"https://{domain}",
                    "domain": domain,
                    "evidence_url": url,
                    "evidence_quote": (r.get("description") or "")[:200],
                    "query": "",
                }
                if not _is_plausible_brand(cand):
                    continue  # evidence says enterprise/public/giant — outside the ICP
                candidates[domain] = cand

    # Pass B — LLM mines articles/listicles for named companies the
    # deterministic pass can't see.
    extraction = _llm_json([
        {"role": "system", "content": "You extract real companies from search results. Respond ONLY with JSON."},
        {"role": "user", "content": DISCOVERY_EXTRACTION_PROMPT.format(
            digest=digest[:14000], target=limit)},
    ])
    for c in extraction.get("companies", []):
        website = _clean_website(c.get("website"))
        domain = _domain_from_url(website)
        if not domain or _is_excluded_domain(domain) or not re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", domain):
            continue
        if domain not in candidates:
            candidates[domain] = {
                "name": (c.get("name") or domain).strip(),
                "website": f"https://{domain}",
                "domain": domain,
                "evidence_url": c.get("evidence_url") or "",
                "evidence_quote": c.get("evidence_quote") or "",
                "query": "",
            }

    added = _mine_listicles(result_sets, candidates, limit)
    log.info(f"Discovery: {len(candidates)} unique candidate companies "
             f"({added} from listicle mining; backend={settings.research_backend}, "
             f"{len(queries)} queries, one search run)")
    return list(candidates.values())[:limit]


# ── phase 2: enrichment ──────────────────────────────────────────────

def _candidate_pages(candidate: dict) -> list[str]:
    return [candidate["website"], f"{candidate['website']}/about"]


def research_companies(candidates: list[dict], target: int | None = None,
                       run_id: int | None = None) -> list[db.Lead]:
    """Batch-research candidates: one scrape run for all pages, then per-company
    LLM fact extraction. Returns the created Leads (existing ones are skipped)."""
    target = target or settings.leadgen_target_company_count

    # skip already-researched domains
    todo: list[dict] = []
    with db.Session() as s:
        known = {d.lower() for (d,) in s.query(db.Lead.domain).all()}
    for cand in candidates:
        domain = _domain_from_url(cand["website"])
        if domain and domain not in known and len(todo) < target + 10:
            todo.append(cand)

    if not todo:
        log.info("No new candidates to research")
        return []

    all_pages = [u for cand in todo for u in _candidate_pages(cand)]
    log.info(f"Batch-scraping {len(all_pages)} pages for {len(todo)} candidates "
             f"(backend={settings.research_backend})")
    try:
        scraped = _scrape_pages(all_pages)
    except (apify.ApifyError, firecrawl.FirecrawlError) as e:
        raise RuntimeError(f"Research backend ({settings.research_backend}) scrape failed: {e}") from e
    log.info(f"Scrape returned text for {len(scraped)}/{len(all_pages)} pages")

    created: list[db.Lead] = []
    for cand in todo:
        if len(created) >= target:
            break
        lead = _research_one(cand, scraped, run_id=run_id)
        if lead:
            created.append(lead)
    log.info(f"Research done: {len(created)} leads with sourced facts")
    return created


# Facts that describe the page rather than the company are junk — filter in code.
JUNK_FACT_RE = re.compile(
    r"\b(404|page (?:does not exist|not found)|redirect|cookie|javascript is required|"
    r"terms of service|privacy policy|sign in|log in|subscribe to our newsletter)\b",
    re.I,
)


def _research_one(candidate: dict, scraped: dict[str, dict],
                  run_id: int | None = None) -> db.Lead | None:
    domain = _domain_from_url(candidate["website"])
    facts: list[dict] = []
    company_name = candidate["name"]
    contact_person = None

    for url in _candidate_pages(candidate):
        page = scraped.get(url)
        if not page:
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
            if JUNK_FACT_RE.search(fact):
                continue  # page-level noise, not a company fact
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
            source_of_truth=candidate.get("evidence_url") or "web-search",
            facts_json=json.dumps(facts),
            status="researched",
            discovery_run_id=run_id,
        )
        s.add(lead)
        s.commit()
        s.refresh(lead)
        db.log_agent_event(
            "research", lead_id=lead.id,
            summary=f"Researched {company_name}: {len(facts)} facts "
                    f"({settings.research_backend} backend)",
            detail={"facts": [f["fact"] for f in facts]},
        )
        return lead


def research_company(candidate: dict) -> db.Lead | None:
    """Single-company path (kept for targeted one-off research)."""
    return research_companies([candidate], target=1)


def run_discovery_pipeline(target: int | None = None) -> list[db.Lead]:
    """Full run: discover candidates, research them in one batch."""
    target = target or settings.leadgen_target_company_count
    candidates = discover_companies(target + 10)
    return research_companies(candidates, target=target)
