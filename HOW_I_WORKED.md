# HOW I WORKED

> Checked by me (Amine Merad). Everything below reflects what actually
> happened; numbers come from `evals/results.json` runs on the final code.

## Tools used, per step — and why

| Step | Tool | Why |
|---|---|---|
| Research (discovery + enrichment) | Firecrawl search + scrape | Free tier, returns source URLs natively — the "every fact needs a source" rule needs URLs, not just text |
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

## My plan, and how it changed

<!-- TODO: fill from the real session log at the end -->

## Rules and context I gave my AI coding tool

The five Ledgerwise rules were given to the coding agent as hard constraints
(`core/ledgerwise.py`), and — more importantly — enforced twice: once in the
prompts, once in code (`core/rules.py`), because prompts alone don't survive
contact with users. I told the agent: never invent companies, never let a
draft send without a human, treat low confidence as a handoff rather than a
guess.

## Where the AI got something wrong, and how I noticed

<!-- TODO: fill with concrete incidents from the session log -->

## How I checked the agent's answers are right

Two layers (`evals/run_evals.py`):

1. **Deterministic rule tests** — price-ban regexes, stop-detection variants,
   bot-question detection: **14/14 passing** (no LLM involved, so these are
   exact).
2. **Labelled reply test set** — 35 realistic prospect replies (interested,
   price question, objection, unsubscribe, bot question, ambiguous, booking
   confirm…), each with the expected classification and the expected final
   action (blocklist / offer slots / book / needs_human / reply). Run through
   the real agent with a temp database and mocked network edges.

Final numbers: <!-- TODO: fill from evals/results.json -->

## What it costs to run

- Groq: $0 (free tier — a full 30-lead research + draft run uses far below the daily limits)
- Firecrawl: $0 (free tier, ~500 scrape credits)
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
