# Ledgerwise Case — Plan

Unscale case: AI platform for Ledgerwise (US bookkeeping firm) that researches,
qualifies, writes, replies and books calls — sales team in control.

Built on the social-automation codebase (reuses its architecture: core/llm,
core/db SQLite, agents/, api/ FastAPI, dashboard/ React+Vite, Docker deploy).

## Stack decisions

| Layer | Tool | Why |
|---|---|---|
| Text LLM | Groq (llama-3.3-70b / llama-3.1-8b) | free tier, already wired in core/llm.py |
| Research | Firecrawl (search + scrape) | free tier, returns markdown + URL per source |
| Email send | Resend | real SMTP send from approved drafts, cheap, clean API |
| Email receive | Resend inbound webhook | replies land in the platform automatically |
| Booking | Cal.com API (free tier) | real slots, real bookings |
| Backend | FastAPI + SQLAlchemy/SQLite | existing repo pattern |
| Dashboard | React + Vite | existing repo pattern |
| Deploy | Railway (Docker) | repo already Dockerized |

## Architecture

```
Firecrawl search  →  Lead profiles (facts[] each with source_url + quote)
        →  Qualify (score 0-100 + reasons[] each with source)
        →  Draft first email (every fact tied to a research source)
        →  Human approves / edits / rejects  →  Resend send
inbound reply (Resend webhook) → ReplyAgent:
        classify (interested / question / objection / not_interested / bot_question / booking_intent / other)
        rules: stop→blocklist forever · no prices ever · honest about bot
               unsure→hand to human · booking intent→offer real Cal.com slots
        auto-send only when confident; else flag for human
booking → Cal.com API → booked call visible in dashboard
```

## Rules enforced in code (not just prompt)

1. Never quote a price — banned-token check on every outbound draft.
2. Facts must have sources — email drafts reference research fact ids; grounding
   check fails the draft if a fact has no source.
3. Stop/unsubscribe/not interested → blocklist table, every send checks it.
4. "Are you a bot?" → honest answer, never denied.
5. Low confidence → thread flagged `needs_human`, no auto-send.

## Data model (new tables)

- `leads` — company profile, fit score, status, research facts (JSON with sources)
- `email_drafts` — AI draft, human edit, status (draft/approved/rejected/sent)
- `email_messages` — thread messages in/out, direction, agent vs human
- `threads` — one per lead email thread, takeover flag, needs_human flag
- `booked_calls` — Cal.com booking id, slot time, lead, status
- `blocklist` — never contact again
- `agent_events` — audit log of every agent decision

## Build order

1. Settings + db tables + migrations
2. Firecrawl research pipeline (discover ≥30 candidates, enrich with facts+sources)
3. Qualify (score + reasons with sources)
4. Draft emails (grounded)
5. Approval flow + Resend send
6. ReplyAgent (classification, rules, handoff, slot offering)
7. Cal.com booking
8. Dashboard: Leads / Email review / Conversations / Calls
9. Evals (reply test set + rule checks) with accuracy numbers
10. Railway deploy + HOW_I_WORKED.md + Loom
