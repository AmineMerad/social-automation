# Ledgerwise AI GTM Platform

AI platform for **Ledgerwise**, a US bookkeeping firm serving e-commerce brands
($1M–$10M revenue, 5–50 employees). It researches real companies with sources,
qualifies them against the client's ICP, drafts grounded first emails, answers
prospect replies, and books calls — **with the sales team in control of every
outbound action**. It also runs Ledgerwise's own content pipeline: post ideas
proposed by the agent, captions generated per channel, approved by the team.

## How it fits together

Three AI capabilities, chained by **LangGraph** graphs (`orchestration/`).
Control flow lives in the graphs; capability code lives in `core/` and
`agents/` — graphs route state, they don't reimplement anything. Every graph
step is traced to **LangSmith** (when tracing is enabled) and logged to an
`agent_events` audit table in the database.

```mermaid
flowchart LR
    subgraph ENTRY["orchestration/gtm.py — run_goal(goal)"]
        G["route to capability"]
    end

    G -->|find leads| LP["lead_pipeline"]
    G -->|inbound reply| RP["reply_pipeline"]
    G -->|propose content| CP["content_pipeline"]

    LP --> HG1["HUMAN GATE<br/>email review"]
    RP --> HG2["HUMAN GATE<br/>low confidence / takeover"]
    CP --> HG3["HUMAN GATE<br/>idea voting"]

    HG1 --> SEND["Resend<br/>approved email only"]
    SEND --> RP

    LP & RP & CP -. trace .- LS["LangSmith"]
    LP & RP & CP -. events .- DB[("agent_events +<br/>discovery_runs ledger")]
```

## The lead pipeline

`orchestration/lead_pipeline.py` — discover → research → qualify → draft.
The graph ends at the review queue: nothing sends without a human.

```mermaid
flowchart TD
    START((START)) --> DISC["discover<br/>11 ICP-signal queries (funding, finance hiring,<br/>channel growth, listicle surfaces)<br/>+ listicle mining: crawl 'Top N DTC brands'<br/>articles, extract every named brand<br/>+ size-hint & non-US TLD filters"]
    DISC -->|"error → END"| X1((END))
    DISC --> RES["research<br/>batch-crawl each candidate's site<br/>(Apify Website Content Crawler —<br/>one run for all pages)<br/>every fact: source URL + verbatim quote"]
    RES -->|"error → END"| X2((END))
    RES --> QUAL["qualify<br/>1. ICP size gate in code:<br/>public/IPO · >50 employees · >$10M revenue<br/>→ disqualified with the fact quoted<br/>2. LLM score 0-100,<br/>every reason cites fact indices"]
    QUAL --> DRAFT["draft<br/>first email from researched facts only;<br/>each claim mapped to a fact id;<br/>price-language regex gate"]
    DRAFT --> X3((END))
    X3 -.-> RV["→ human review queue<br/>(approve / edit / reject)"]
```

Discovery deliberately over-samples (2× the target): roughly 40–50% of
candidate sites block datacenter crawlers, so the research stage works on the
sites it can actually read.

## The reply pipeline

`orchestration/reply_pipeline.py` — every inbound email (Resend
`email.received` webhook, svix-verified) flows through this graph:

```mermaid
flowchart TD
    START((START)) --> GATE["gate — rule engine in code<br/>'stop / unsubscribe / remove me' →<br/>blocklist forever, thread closed"]
    GATE -->|"stop detected"| BLOCK["block_lead<br/>blocklist table checked before<br/>every future send and reply"]
    GATE -->|"existing contact"| RESOLVE["resolve_lead"]
    GATE -->|"unknown sender"| HAND1["handoff → needs_human"]
    RESOLVE --> THREAD["open_thread<br/>record inbound on the thread"]
    THREAD --> CLASS["classify (LLM)<br/>booking_intent · booking_confirmed ·<br/>question · objection · bot_question ·<br/>not_interested · unsure"]
    CLASS -->|"not_interested / unsure /<br/>low confidence"| HAND2["handoff → needs_human<br/>agent stands down"]
    CLASS -->|"bot_question"| HONEST["answer — honestly:<br/>'I'm an AI assistant working with<br/>Ledgerwise's team…' — never denied"]
    CLASS -->|"objection / question"| ANSWER["answer — grounded in the<br/>Ledgerwise context"]
    CLASS -->|"booking_intent"| SLOTS["offer_slots<br/>real Cal.com availability"]
    CLASS -->|"booking_confirmed"| BOOK["book_call<br/>Cal.com API v2 — verified slot only"]
    BLOCK --> X((END))
    HAND1 & HAND2 & HONEST & ANSWER & SLOTS & BOOK --> X
```

`bot_question` classification gets an honest answer by rule, not by prompt
hope — the agent never denies being an AI. Anything ambiguous (an odd reply, a
pricing question the agent can't answer from context, a misrouted confirm)
lands on the `needs_human` handoff and appears in the dashboard Inbox, where a
human can take over the thread.

## The content pipeline

`orchestration/content_pipeline.py` — the agent proposes on-ICP post ideas
(payout schedules, inventory accruals, what VCs ask about your books…). The
team votes on each idea; once every non-rejected idea is decided, the plan
finalizes and the agent generates caption sets per channel (LinkedIn / X /
Instagram / TikTok) in Ledgerwise's voice. Team approval gates every step.

## Calls & the calendar

Booking runs on the team's real Cal.com availability (`integrations/calcom.py`
— API v2; the event type, e.g. "Intro call, 30m", is configured once in
Settings → Calendar). Three booking paths, all recorded on the Calls page and
on the lead's Journey timeline:

1. **The agent books** — a prospect who wants a call gets real open slots
   offered in the reply; when they confirm a time that was actually offered
   (the exact ISO times are stored on the outbound message), the agent books
   it via Cal.com. A confirm for a time we never offered goes to a human.
2. **The team books** — open any conversation in the Inbox → **Book a call**
   → click one of the next 7 days' real slots; the lead is booked in Cal.com,
   the thread flips to `booked`, and the call shows with its
   `cal.com/booking/<uid>` link.
3. **Directly in Cal.com** — works as always, but stays invisible to the
   platform (no thread linkage), so use it only for non-lead meetings.

## The client's rules, enforced in code (`core/rules.py`)

| # | Rule | Enforcement |
|---|---|---|
| 0 | Customer is $1M–$10M, 5–50 employees, US | ICP size gate at discovery (size-hint regexes, non-US TLDs) **and** at qualification (`icp_size_gate` disqualifies with the fact quoted — public/IPO, >50 employees, >$10M revenue). Funding amounts never trip it — raising money is a warm signal |
| 1 | Never quote a price | Regex gate on every outbound draft and every agent reply; a failing send is refused and flagged |
| 2 | Never claim what isn't true | Facts stored only with source; draft claims map to fact ids; human edits are re-grounded against stored facts |
| 3 | Stop → never contact again | `blocklist` table checked before every send and reply; stop-detection catches variants ("remove me", "unsubscribe", …) |
| 4 | Honest about being a bot | `bot_question` classification gets an honest auto-reply — never denied |
| 5 | Unsure → human | Confidence threshold + explicit `unsure` flag; thread flagged `needs_human`, agent stands down |

## Guardrails on cost

Discovery is the only stage that bills per-run (Apify), so it's rate-limited
in `core/usage.py`:

- **One live run at a time** — a second request is refused with the current run's status
- **Max 3 runs per 24h** (`MAX_DISCOVERY_RUNS_PER_DAY`)
- **Soft budget stop** — the platform checks live Apify usage and refuses to
  start a run when remaining credit falls below `DISCOVERY_SOFT_BUDGET_USD`
  (default $3.50 of Apify's $5/month credit), so a run can never burn the
  whole monthly credit

Every run is recorded in a `discovery_runs` ledger (candidates → researched →
qualified → drafted funnel counts, per-run events, budget snapshot before/after)
and is visible on the dashboard's **Runs** page. Leads carry the `discovery_run_id`
that produced them, so history survives restarts.

## Stack

| Layer | Choice | Notes |
|---|---|---|
| Text LLM | Groq — `openai/gpt-oss-120b` (main), `openai/gpt-oss-20b` (fast) | Free tier |
| Research | Apify — Google Search Scraper + Website Content Crawler | One actor run per phase, batched; Firecrawl kept as fallback (`RESEARCH_BACKEND=firecrawl`) |
| Email | Resend | Send + inbound `email.received` webhook (svix) |
| Booking | Cal.com API v2 | Real slots, real bookings |
| Orchestration | LangGraph | Three capability graphs + goal router |
| Tracing | LangSmith | Free dev tier; complements the `agent_events` audit table |
| Backend | FastAPI + SQLAlchemy / SQLite | Survives deploys on a volume |
| Dashboard | React + Vite | Light theme; Leads / Lead detail (with the research → email → call Journey timeline) / Email review / Inbox (book a call) / Calls / Runs / Content / Settings |
| Deploy | Docker → Render | One service: the image serves API + dashboard; free tier (ephemeral disk documented in `render.yaml`) |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # fill in the keys (see below)

./.venv/bin/python -m core.db                       # init database
./.venv/bin/uvicorn api.app:app --port 8000         # API + dashboard

cd dashboard && npm install && npm run dev          # dev UI on :5173
```

Or with the Makefile: `make init && make dev` (both servers), `make check`,
`make evals`, `make gate`.

### Keys (.env)

| Key | Where |
|---|---|
| `GROQ_API_KEY` | console.groq.com |
| `APIFY_API_TOKEN` | apify.com → Settings → API & Integrations |
| `RESEND_API_KEY` + `RESEND_FROM` | resend.com — set from **Settings → Email** in the dashboard (domain verified at resend.com/domains first) |
| `REPLY_INBOX_WEBHOOK_SECRET` | Resend → Webhooks → signing secret (svix) |
| `CALCOM_API_KEY` + `CALCOM_EVENT_TYPE_ID` | cal.com → Settings → Developer — set from **Settings → Calendar** in the dashboard (it can list your event types to pick the id) |
| `LANGSMITH_API_KEY` + `LANGSMITH_TRACING=true` | smith.langchain.com (optional) |
| `MAX_DISCOVERY_RUNS_PER_DAY`, `DISCOVERY_SOFT_BUDGET_USD` | optional cost guardrails |
| `DASHBOARD_API_KEY` | optional: require it as a login for the dashboard |

### Webhooks (reply / booking flow in production)

- Resend "email.received" → `POST /webhooks/resend` (svix signature verified)
- Cal.com booking events → `POST /webhooks/calcom`

## Running the pipeline (CLI)

```bash
python main.py leads discover --target 30   # research 30 real companies
python main.py leads qualify --all          # score them (size gate first)
python main.py leads draft --all            # draft first emails
python main.py reply simulate founder@x.com "yes let's talk"   # test the agent
python main.py plan propose --count 6       # content: ideas → vote → generate
python -m evals.run_evals --agent           # run the reply eval set
```

The same actions exist in the dashboard (Leads → Discover, Review, Inbox,
Calls, Plans, Runs) — discovery there runs server-side, so a run survives
page reloads.

## Evals and the merge gate

Three layers (`evals/`), wired as a CI merge gate:

1. **Deterministic rule tests** (`evals/run_evals.py`) — price-ban regexes,
   stop-detection variants, bot-question detection, plus 8 ICP size-gate
   cases: **22/22** (no LLM involved, so these are exact).
2. **Labelled reply test set** — 35+ realistic prospect replies (interested,
   price question, objection, unsubscribe, bot question, ambiguous, booking
   confirm…), each with the expected classification and final action, run
   through the real agent against a temp database with mocked network edges.
   Latest: **34/35 (97.1%)**.
3. **Draft-quality judge calibration** (`evals/judge.py`) — an LLM judge
   scores drafts on groundedness, tone and no-price, but only counts once it
   agrees with the human-rated sample in `evals/judge_cases.json`.

**Merge gate**: `python -m evals.run_evals --agent --gate` fails (exit 1)
unless the run meets `evals/baseline.json` — rules 100%, safety cases
(blocklist / no-price / bot-honesty) zero-tolerance, accuracy ≥ baseline, and
the labelled set may not silently shrink. Runs automatically on every PR via
`.github/workflows/evals.yml`; without a `GROQ_API_KEY` secret it runs in
loud mock mode so the repo stays green until the key lands.

### CI: how the gate runs

`.github/workflows/evals.yml` runs on every PR and every push to `main`:

1. Installs `requirements.txt` on Python 3.13.
2. If the `GROQ_API_KEY` **Actions secret** is set, the agent harness and the
   judge run against the real Groq models — so prompt changes are
   regression-tested pre-merge, not just the rule engine.
3. If the secret is absent, both run in mock mode: the harness plumbing is
   still exercised (same temp-DB, same rule engine, same gate thresholds)
   and the run is loudly labelled mock, so the repo stays green but proves
   less. The first real-key run replaces the mock numbers — update
   `evals/baseline.json` in the same PR, with the why in the description.
4. The reports (`gate_report.json`, `judge_report.json`, `results.json`)
   are uploaded as a workflow artifact on every run, whether the gate
   passed or failed — open the run in Actions and download `eval-reports`
   to see exactly which cases moved.

To give the gate its real LLM: GitHub repo → **Settings → Secrets and
variables → Actions → New repository secret**, name `GROQ_API_KEY`, value
from console.groq.com. The judge's own accuracy ceiling stays calibrated
by `evals/judge_cases.json` regardless of which model runs it.

Update the baseline deliberately, in the same PR that changes the numbers,
with the why in the PR description.

## Project layout

```
core/           config, db, llm, rules (client rules + ICP gate), research,
                qualify, outreach, planning/content, ledgerwise context, usage
agents/         reply agent (classification, rules, booking, handoff)
orchestration/  LangGraph graphs: gtm router, lead/reply/content pipelines
integrations/   apify, firecrawl (fallback), resend, calcom clients
api/            FastAPI: leads, drafts, threads, calls, plans, runs,
                settings (email/calendar config), webhooks
dashboard/      React UI (Home / Leads / Review / Inbox / Calls / Runs /
                Plans / Settings)
evals/          rule + agent eval harness, judge calibration, baseline
```
