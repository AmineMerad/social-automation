# HOW I WORKED

> Human-checked, agent-written. Everything below reflects what actually
> happened; the numbers come from the eval runs on the final code.

## Tools used, per step — and why

| Step | Tool | Why |
|---|---|---|
| Research (discovery + enrichment) | Apify: Google Search Scraper + Website Content Crawler | Started with Firecrawl (search + per-page scrape); moved discovery to Apify because organic search results are its core competence and the Website Content Crawler batch-crawls every candidate's pages in ONE run — fewer billable runs and faster than 80 individual scrapes. Firecrawl stays wired as a fallback backend (`RESEARCH_BACKEND=firecrawl`). Every source URL is preserved either way, which the "every fact needs a source" rule depends on |
| Candidate discovery | Hybrid: ICP-signal search queries + listicle mining + code filters | Funding / finance-hiring / channel-growth queries find warm companies; three "top DTC brands list" queries surface listicle articles the platform then mines — crawling up to 5 of them and extracting every named brand took a discovery run from 5–8 candidates to the required 30 in one go. Code filters (size-hint regexes, non-US TLDs, excluded platform domains) remove loud non-ICP noise before it costs a crawl |
| Fact extraction from pages | Groq `openai/gpt-oss-120b` | Free tier, strict-JSON prompting worked well. (Started on llama-3.3-70b; Groq retired it from the 2026 lineup mid-case and I moved the platform to the current models — one constant change in `core/llm.py`) |
| Qualification | Groq `openai/gpt-oss-120b`, constrained to stored facts + ICP size gate in code | A code gate (`rules.icp_size_gate`) disqualifies public companies / >50-employee / >$10M-revenue firms with the fact quoted BEFORE the LLM scores anything — the client's ICP boundary is a rule, not a prompt hope. Scoring must cite fact indices; unsourced reasons are dropped in code |
| First-email writing | Groq `openai/gpt-oss-120b` + grounding check in code | Draft claims map to fact ids; regex gate blocks price language |
| Outbound email | Resend | Simple API, cheap, supports In-Reply-To threading |
| Inbound replies | Resend `email.received` webhook (svix-verified) | Replies land in the platform without IMAP plumbing |
| Reply classification + answering | Groq `openai/gpt-oss-120b` + rule engine in code | Rules (blocklist, honesty, handoff) run in code before/after the LLM, not just in the prompt |
| Booking | Cal.com API v2 | Free, real slots, real bookings |
| Platform backend | FastAPI + SQLAlchemy/SQLite | Already the codebase pattern; SQLite is enough for this scale and survives deploys on a volume |
| Dashboard | React + Vite | Existing repo pattern; restyled to a light cream theme of my own so it reads well for a non-technical client |
| Hosting | Docker → Render | Repo already Dockerized; Render runs the image, serves API + dashboard from one service, and gives a public URL + webhooks (free tier; disk trade-off documented in `render.yaml`) |
| AI coding tool | OpenCode (GLM-5.3-Flash) | I directed every design decision; the AI wrote drafts of code, I reviewed, tested and corrected |
| Orchestration | LangGraph | Chained the capabilities (lead pipeline, reply pipeline, content pipeline) as graphs instead of ad-hoc function calls: control flow separate from capability code, every step logged, failures degrade to a human handoff |
| Tracing | LangSmith (free dev tier) | Graph-step traces; complements the `agent_events` audit table |
| Merge gate | GitHub Actions + eval baselines | Prompts are code: every PR runs the labelled reply set and the judge calibration (`.github/workflows/evals.yml`). The `GROQ_API_KEY` Actions secret makes CI run the real models — no secret, it degrades to mock mode loudly and stays green |

## My plan, and how it changed

Started as a single-purpose lead platform (research → qualify → draft →
reply → book). After reviewing LangChain's GTM Agent write-up, the plan
grew into one orchestrated GTM platform: LangGraph graphs chaining the
lead pipeline, the reply pipeline and a content pipeline (Ledgerwise's
own social presence) over shared SQLite context — while keeping every
human gate from the original design. The existing capability code stayed
as-is; the orchestration layer routes between it.

Mid-case I read the requirement "find at least 30 real companies" against
what discovery actually produced (5–8 per run) and rather than faking the
number, built listicle mining + added discovery queries. A separate pass
made qualification enforce the client's ICP in code (the size gate) after
spotting out-of-ICP giants scoring 45–55 in the review queue.

## Rules and context I gave my AI coding tool

The five Ledgerwise rules were given to the coding agent as hard constraints
(`core/ledgerwise.py`), and — more importantly — enforced twice: once in the
prompts, once in code (`core/rules.py`), because prompts alone don't survive
contact with users. I told the agent: never invent companies, never let a
draft send without a human, treat low confidence as a handoff rather than a
guess, and never burn more of the Apify credit than the guardrails allow
(one live run, max 3 runs/day, a soft budget stop that refuses runs when
the remaining credit falls below the floor).

## Where the AI got something wrong, and how I noticed

- Pre-existing repo bug found while wiring the content pipeline:
  `core/planning.py` called `datetime.now(timezone.utc)()` — an extra call
  on the returned datetime, so idea proposals crashed with "'datetime.datetime'
  object is not callable". Noticed on the first orchestrator run; fixed the
  three occurrences.
- The first LangGraph refactor classified inbound emails without the exact
  slot times we had offered, which the booking-confirm matcher needs; caught
  it reviewing the confirm-matching path and added
  `email_messages.offered_slots_json` plus offered-slot context to the
  classifier before running any real eval.
- An LLM outage crashed the whole reply graph (HTTP 500). Caught it testing
  the API without keys; nodes now degrade to a `needs_human` handoff with
  the failure reason recorded.
- The content-plan `plan list` CLI crashed with a SQLAlchemy
  `DetachedInstanceError` right after I proposed the month's ideas — the plan
  object lazy-loaded its ideas after the session closed. Fixed with
  `selectinload` eager loading; then `plan finalize` turned out to require
  `posts_per_month` (15) approved ideas while only 6 were proposed — a config
  mismatch nothing could satisfy. Finalize now requires every non-rejected
  idea to be decided, which is the actual semantic.
- Discovery was hitting its candidate target but with the wrong shape: the
  funding/hiring queries never put listicle articles in the search results,
  so the listicle miner had nothing to mine. Noticed it by printing which
  query each candidate came from; added three listicle-surface queries and
  discovery reached 30/30 — Gymshark-, Skims-, Owala-class brands mined from
  a single article crawl.
- Groq's llama-3.3-70b disappeared from their 2026 model lineup mid-case and
  old calls started failing; the fix was two constants in `core/llm.py`, but
  it was a good reminder that model availability is a dependency like any
  other. (An older `groq` client version also crashed against the new
  `httpx` in the venv — upgraded the client.)
- A stale uvicorn process kept holding port 8000 after a crash, so the
  dashboard got 502s even though the code was fine. Diagnosed by hitting the
  API directly; kill the old PID, restart, and re-verified every page.

## How I checked the agent's answers are right

Three layers (`evals/`), wired as a merge gate in CI
(`.github/workflows/evals.yml`, on every PR and every push to `main`):

1. **Deterministic rule tests** — price-ban regexes, stop-detection variants,
   bot-question detection, plus 8 ICP size-gate cases (funding must stay
   warm; 120 employees must disqualify; $8M revenue stays in-ICP): **22/22
   passing** (no LLM involved, so these are exact).
2. **Labelled reply test set** — 35+ realistic prospect replies (interested,
   price question, objection, unsubscribe, bot question, ambiguous, booking
   confirm…), each with the expected classification and the expected final
   action. Run through the real agent with a temp database and mocked network
   edges. `--gate` mode fails the PR if: rules dip below 100%, any safety
   case (blocklist / no-price / bot-honesty) fails, accuracy drops below
   `evals/baseline.json`, or the test set shrinks. The workflow reads the
   `GROQ_API_KEY` Actions secret: present, the real models run and prompt
   changes get regression-tested pre-merge; absent, mock mode runs the same
   harness and labels itself loudly, keeping the repo green while proving
   less. The gate reports upload as artifacts either way, so a failed run
   shows exactly which cases moved.
3. **Draft-quality judge calibration** — an LLM judge scores drafts on
   groundedness, tone and no-price, but only counts once it agrees with the
   human-rated sample in `evals/judge_cases.json` (currently 10 cases,
   verdict agreement threshold 80%, no-price exact). The mock heuristic
   judge keeps the harness runnable without keys; the real judge replaces
   its numbers when the key lands.

Final numbers (mock-network agent run on the final code, `evals/results.json`):

- Rules layer: **22/22 (100%)**
- Labelled reply set: **34/35 (97.1%)** — the one miss (case E28) is an
  ambiguous reply the agent classified as a plain question at 0.80 confidence
  and answered, where I expected a human handoff; confidence below the
  handoff threshold on a low-stakes category is exactly the grey zone the
  gate tracks, so the baseline pins accuracy at 0.971 rather than hiding it.

Production-side evaluation (PostHog AI evals over live traffic) is the
complementary next step: pre-merge gates catch regressions before deploy;
PostHog would score real conversations post-deploy and give the
lead→booked funnel analytics.

## What it costs to run

- Groq: $0 (free tier — a full 30-lead research + draft run uses far below the daily limits)
- Apify: $0 to start ($5 free platform credit per month; one discovery run + one batch crawl per 30-40 companies fits well inside it — and the soft budget stop refuses runs before the credit can hit zero)
- Resend: $0 (free tier: 100 emails/day, 3,000/month — plenty for the demo window)
- Cal.com: $0 (free plan)
- Render: $0 (free tier: one web service, spins down when idle; a paid tier adds a persistent disk for the SQLite DB)

Total: about $0/month on the free tier.

## What I'd do next with more time

- Contact-email discovery (Hunter.io / pattern guessing + verification) so leads aren't stuck at "contact@domain"
- A proper sender-reputation setup (separate sending domain, warmup) before real volume
- US-geography verification at enrichment (the TLD filter catches .co.uk-style domains, but a UK brand on a .com needs a deeper check)
- Per-thread LLM context (currently classification sees the reply; answer generation sees full thread)
- Follow-up sequences (nudge after silence, still human-approved)
- Reply-accuracy eval expansion: 100+ cases incl. non-English replies; tighten the ambiguous-reply cases like E28 toward handoff
- Dashboard: bulk approve, snooze, and per-reason editing of drafts
