# Ledgerwise — AI Lead Platform

AI platform for Ledgerwise (a US bookkeeping firm for e-commerce brands) that
researches real companies, qualifies them with sources, drafts personal first
emails, answers replies, and books calls — with the sales team in control of
everything. Plus a content pipeline: Ledgerwise's own social content,
proposed by the agent and approved by the team.

The AI capabilities are chained by LangGraph graphs (`orchestration/`);
traced with LangSmith when enabled.

## The pipeline

```
1. RESEARCH   Web search over ICP signals (funding, finance hiring,
              channel growth) → candidates extracted → their sites
              batch-crawled (Apify, one run for all pages; Firecrawl
              fallback). Every fact stored carries its source URL +
              verbatim quote.

2. QUALIFY    Score 0-100. Every reason cites a research fact (source + quote).
              Unsourced reasons are dropped in code.

3. WRITE      First email drafted from research facts only. Each factual
              claim is mapped back to a fact id (grounding list).

4. REVIEW     Nothing sends without a human: approve as-is, edit, or reject.
              Edits are re-grounded against the stored facts.

5. REPLY      Prospects reply (Resend inbound webhook). Rule engine first:
              "stop/unsubscribe" → blocklisted forever, thread closed.
              Then the agent classifies (booking intent / booking confirmed /
              question / objection / bot question / not interested), answers
              grounded in the Ledgerwise context, offers real Cal.com slots,
              and books verified slots. Low confidence, ambiguity, pricing
              questions it can't answer, anything unusual → handed to a human.

6. BOOK       Cal.com API: real open slots, real bookings, visible in the
              dashboard with the booking link.
```

## The five client rules, enforced in code (`core/rules.py`)

| Rule | Enforcement |
|---|---|
| Never quote a price | Regex gate on every outbound draft + every agent reply; failing send is refused and flagged |
| Never claim what isn't true | Facts stored only with source; drafts must map claims→facts; human edits are re-grounded |
| Stop → never contact again | `blocklist` table checked before every send and reply; "remove me" detection catches variants |
| Honest about being a bot | `bot_question` classification gets an honest auto-reply; never denied |
| Unsure → human | Confidence threshold + explicit `unsure` flag; thread flagged `needs_human`, agent stands down |

## Stack

- **Text LLM:** Groq (llama-3.3-70b) — free tier
- **Research:** Apify (Google Search Scraper + Website Content Crawler) — one actor run per phase, batched; Firecrawl kept as a fallback backend
- **Email:** Resend (send + inbound webhook)
- **Booking:** Cal.com API v2 (free)
- **Backend:** FastAPI + SQLAlchemy/SQLite
- **Dashboard:** React + Vite (dark UI, non-technical friendly)
- **Deploy:** Docker / Railway

## Orchestration: one GTM platform, many capabilities (`orchestration/`)

The platform's AI capabilities are chained by **LangGraph** graphs — the
control flow lives in `orchestration/`, the capability code in `core/` and
`agents/` (graphs route state; they don't reimplement):

```mermaid
flowchart LR
    G["gtm.run_goal(goal)"] --> R{"route"}
    R -- "find leads" --> L["lead_pipeline"]
    R -- "propose content" --> C["content_pipeline"]
    R -- "inbound reply" --> P["reply_pipeline"]
    L --> L1["discover"] --> L2["research"] --> L3["qualify"] --> L4["draft"] --> H["human review gate"]
    P --> P1["rule gate"] --> P2["classify"] --> P3{"route"}
    P3 -- "stop" --> P4["blocklist"]
    P3 -- "unsure" --> P5["handoff"]
    P3 -- "booking" --> P6["slots / book"]
    P3 -- "question" --> P7["answer"] --> H2["send gate"]
```

- `lead_pipeline` — discover → research → qualify → draft; ends at the human review gate
- `reply_pipeline` — every inbound reply: rule gate first, classify, then block / handoff / slots / book / answer
- `content_pipeline` — content idea proposals for Ledgerwise's own social presence; ends at the team voting gate

Capabilities failing (missing key, rate limit) degrade to a human handoff
instead of crashing the run. Tracing goes to LangSmith when
`LANGSMITH_TRACING=true` + `LANGSMITH_API_KEY` are set (free dev tier).

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # fill in the keys (see below)

./.venv/bin/python -m core.db                       # init database
./.venv/bin/python -m core.demo_seed                # optional: demo data for the UI
./.venv/bin/uvicorn api.app:app --port 8000         # API + dashboard

cd dashboard && npm install && npm run dev          # dev UI on :5173
```

### Keys (.env)

| Key | Where |
|---|---|
| `GROQ_API_KEY` | console.groq.com |
| `APIFY_API_TOKEN` | apify.com → Settings → API & Integrations |
| `RESEND_API_KEY` + `RESEND_FROM` | resend.com (verified sender) |
| `RESEND_WEBHOOK_SECRET` | Resend → Webhooks → signing secret |
| `CALCOM_API_KEY` + `CALCOM_EVENT_TYPE_ID` | cal.com → Settings → Developer |

### Webhooks (for the reply/booking flow in production)

- Resend "email.received" → `POST /webhooks/resend` (svix signature verified)
- Cal.com booking events → `POST /webhooks/calcom`

## Running the pipeline (CLI)

```bash
python main.py leads discover --target 30   # research 30 real companies
python main.py leads qualify --all          # score them
python main.py leads draft --all            # draft first emails
python main.py reply simulate founder@x.com "yes let's talk"   # test the agent
python -m evals.run_evals --agent           # run the reply eval set
```

## Evals and the merge gate

- `evals/run_evals.py` — deterministic rule-engine tests (price ban, stop
  detection, bot question) + a labelled reply test set run through the
  real agent; accuracy is written to `evals/results.json`.
- **Merge gate**: `python -m evals.run_evals --agent --gate` fails (exit 1)
  unless the run meets `evals/baseline.json` — rules 100%, safety cases
  (blocklist / no-price / bot-honesty) zero-tolerance, accuracy ≥ baseline,
  and the labelled set may not silently shrink. Runs automatically on
  every PR via `.github/workflows/evals.yml`; without a key it runs in
  loud mock mode so the repo stays green.
- **Judge calibration**: `evals/judge.py` scores drafts (groundedness,
  tone, no-price) but must first agree with the human-rated sample in
  `evals/judge_cases.json`; below the agreement threshold its scores
  don't count and the gate fails.
- Update the baseline deliberately, in the same PR that changes the
  numbers, with the why in the description.

## Project layout

```
core/           config, db, llm, rules, research, qualify, outreach, ledgerwise context
agents/         reply agent (classification, rules, booking, handoff)
integrations/   apify, firecrawl (fallback), resend, calcom clients
api/            FastAPI: leads, drafts, threads, calls, webhooks
dashboard/      React UI (Leads / Email review / Inbox / Calls)
evals/          rule + agent eval harness
```
