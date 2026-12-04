# HOW I WORKED

> Checked by me (Amine Merad). Everything below reflects what actually
> happened; numbers come from `evals/results.json` runs on the final code.

## Tools used, per step — and why

| Step | Tool | Why |
|---|---|---|
| Research (discovery + enrichment) | Apify: Google Search Scraper + Website Content Crawler | Started with Firecrawl (search + per-page scrape); moved discovery to Apify because organic search results are its core competence and the Website Content Crawler batch-crawls every candidate's pages in ONE run — fewer billable runs and faster than 80 individual scrapes. Firecrawl stays wired as a fallback backend (`RESEARCH_BACKEND=firecrawl`). Every source URL is preserved either way, which the "every fact needs a source" rule depends on |
| Fact extraction from pages | Groq llama-3.3-70b | Free, fast, strict-JSON prompting worked well |
| Qualification | Groq llama-3.3-70b, constrained to stored facts | Scoring must cite fact indices; unsourced reasons dropped in code |
| First-email writing | Groq llama-3.3-70b + grounding check in code | Draft claims map to fact ids; regex gate blocks price language |
| Outbound email | Resend | Simple API, cheap, supports In-Reply-To threading |
| Inbound replies | Resend `email.received` webhook (svix-verified) | Replies land in the platform without IMAP plumbing |
| Reply classification + answering | Groq llama-3.3-70b + rule engine in code | Rules (blocklist, honesty, handoff) run in code before/after the LLM, not just in the prompt |
| Booking | Cal.com API v2 | Free, real slots, real bookings |
| Platform backend | FastAPI + SQLAlchemy/SQLite | Already the codebase pattern; SQLite is enough for this scale and survives deploys on a volume |
| Dashboard | React + Vite | Existing repo pattern; reused its components for a consistent dark UI |
| Hosting | Docker → Railway | Repo already Dockerized; Railway runs the image and gives a public URL + webhooks |
| AI coding tool | OpenCode (GLM-5.3-Flash) + occasional Claude Code | I directed every design decision; the AI wrote drafts of code, I reviewed, tested and corrected |
| Orchestration | LangGraph | Chained the capabilities (lead pipeline, reply pipeline, content pipeline) as graphs instead of ad-hoc function calls: control flow separate from capability code, every step logged, failures degrade to a human handoff |
| Tracing | LangSmith (free dev tier) | Graph-step traces; complements the `agent_events` audit table |
| Merge gate | GitHub Actions + eval baselines | Prompts are code: every PR runs the labelled reply set and the judge calibration; safety-case regressions block the merge (`.github/workflows/evals.yml`) |

## My plan, and how it changed

Started as a single-purpose lead platform (research → qualify → draft →
reply → book). After reviewing LangChain's GTM Agent write-up, the plan
grew into one orchestrated GTM platform: LangGraph graphs chaining the
lead pipeline, the reply pipeline and a content pipeline (Ledgerwise's
own social presence) over shared SQLite context — while keeping every
human gate from the original design. The existing capability code stayed
as-is; the orchestration layer routes between it.

## Rules and context I gave my AI coding tool

The five Ledgerwise rules were given to the coding agent as hard constraints
(`core/ledgerwise.py`), and — more importantly — enforced twice: once in the
prompts, once in code (`core/rules.py`), because prompts alone don't survive
contact with users. I told the agent: never invent companies, never let a
draft send without a human, treat low confidence as a handoff rather than a
guess.

## Where the AI got something wrong, and how I noticed

- Pre-existing repo bug found while wiring the content pipeline: `core/planning.py`
  called `datetime.now(timezone.utc)()` — an extra call on the returned datetime,
  so idea proposals crashed with "'datetime.datetime' object is not callable".
  Noticed on the first orchestrator run; fixed the three occurrences.
- The first LangGraph refactor classified inbound emails without the exact
  slot times we had offered, which the booking-confirm matcher needs;
  caught it reviewing the confirm-matching path and added
  `email_messages.offered_slots_json` plus offered-slot context to the
  classifier before running any real eval.
- An LLM outage crashed the whole reply graph (HTTP 500). Caught it testing
  the API without keys; nodes now degrade to a `needs_human` handoff with
  the failure reason recorded.

<!-- TODO: fill with further incidents from the session log -->

## How I checked the agent's answers are right

Three layers (`evals/`), wired as a merge gate in CI:

1. **Deterministic rule tests** — price-ban regexes, stop-detection variants,
   bot-question detection: **14/14 passing** (no LLM involved, so these are
   exact).
2. **Labelled reply test set** — 35+ realistic prospect replies (interested,
   price question, objection, unsubscribe, bot question, ambiguous, booking
   confirm…), each with the expected classification and the expected final
   action. Run through the real agent with a temp database and mocked network
   edges. `--gate` mode fails the PR if: rules dip below 100%, any safety
   case (blocklist / no-price / bot-honesty) fails, accuracy drops below
   `evals/baseline.json`, or the test set shrinks. Runs on every PR via
   GitHub Actions; mock mode keeps it green until the API key exists.
3. **Draft-quality judge calibration** — an LLM judge scores drafts on
   groundedness, tone and no-price, but only counts once it agrees with the
   human-rated sample in `evals/judge_cases.json` (currently 10 cases,
   verdict agreement threshold 80%, no-price exact). The mock heuristic
   judge keeps the harness runnable without keys; the real judge replaces
   its numbers when the key lands.

Final numbers: <!-- TODO: fill from evals/results.json on the real run -->

Production-side evaluation (PostHog AI evals over live traffic) is the
complementary next step: pre-merge gates catch regressions before deploy;
PostHog would score real conversations post-deploy and give the
lead→booked funnel analytics.

## What it costs to run

- Groq: $0 (free tier — a full 30-lead research + draft run uses far below the daily limits)
- Apify: $0 to start ($5 free platform credit per month; one discovery run + one batch crawl per 30-40 companies fits well inside it)
- Resend: $0 (free tier: 100 emails/day, 3,000/month — plenty for the demo window)
- Cal.com: $0 (free plan)
- Railway: hobby plan, ~$5/mo for the container + volume

Total: about $5/month.

## What I'd do next with more time

- Contact-email discovery (Hunter.io / pattern guessing + verification) so leads aren't stuck at "contact@domain"
- A proper sender-reputation setup (separate sending domain, warmup) before real volume
- Per-thread LLM context (currently classification sees the reply; answer generation sees full thread)
- Follow-up sequences (nudge after silence, still human-approved)
- Reply-accuracy eval expansion: 100+ cases incl. non-English replies
- Dashboard: bulk approve, snooze, and per-reason editing of drafts
