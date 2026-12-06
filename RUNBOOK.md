# RUNBOOK — going live (the day-of checklist)

Everything below takes roughly half a day with the keys ready. The code
side is done; this is the operational path from "keys in .env" to
"submission email sent".

## 0. What you need (all free tiers)

| Key | Where | Unlocks |
|---|---|---|
| `GROQ_API_KEY` | console.groq.com | every LLM step + the CI eval gate |
| `APIFY_API_TOKEN` | apify.com → Settings → API & Integrations | company discovery + batch crawl |
| `RESEND_API_KEY` + `RESEND_FROM` | resend.com (verify your sender/domain first) | real sends + inbound replies |
| `CALCOM_API_KEY` + `CALCOM_EVENT_TYPE_ID` | cal.com → Settings → Developer + your 30-min intro-call event type | real slots + bookings |

Optional: `LANGSMITH_API_KEY` (graph tracing), `LANGSMITH_PROJECT=ledgerwise-gtm`.

## 1. Local real run (~30 min)

```bash
cp .env.example .env           # paste the keys
python -m core.db              # fresh db (data/gtm.db, or DATABASE_URL if set)
python main.py leads discover --target 12   # first run: small, watch it work
```

Check: leads in the dashboard with facts + source URLs; drafts in Email review.
Then scale to the real target:

```bash
python main.py leads discover --target 30
python -m evals.run_evals --agent              # REAL accuracy numbers → HOW_I_WORKED.md
python -m evals.judge --real --gate            # judge calibration with the real judge
```

Watch on the first run: Apify credit spend (should be cents), how many
candidates survive fact extraction, extraction quality. Expect to tune
the discovery queries in `core/research.py` once — that's normal.

## 2. Email + calendar wiring (~30 min)

- Resend: verify your sender domain, create a webhook → `email.received`
  → `<your-url>/webhooks/resend`, copy the signing secret into
  `REPLY_INBOX_WEBHOOK_SECRET`.
- Cal.com: confirm the event type id; `python main.py calls slots` should
  list real times.
- Test the loop: approve a draft in Email review (real send), reply from
  the prospect inbox, watch the reply agent classify + answer; simulator
  (`Inbox → + simulate reply`) covers the rest.

## 3. Deploy (~1 h, Render)

- Render → New → Blueprint → select the repo; `render.yaml` provisions one
  Docker web service (the image serves the API **and** the dashboard — no
  separate frontend deploy needed).
- Set the secret env vars in the Render dashboard (`GROQ_API_KEY`,
  `APIFY_API_TOKEN`, `RESEND_*`, `CALCOM_*`, optional `DASHBOARD_API_KEY`).
- Free tier has an **ephemeral disk**, so set `DATABASE_URL` to your Supabase
  Postgres URI (Project Settings → Database). Tables are created on first boot.
  To carry over local data: `DATABASE_URL=... python -m core.migrate_to_postgres data/gtm.db`
  (refuses to run if the target already has rows).
- Point the Resend webhook (`email.received`) and any Cal.com webhook
  (`/webhooks/calcom`) at the Render URL. Note: the service spins down after
  ~15 min idle on free — the first inbound webhook pays a cold start.
- Verify: `/api/health`, dashboard loads at the service root, one end-to-end thread.

## 4. CI (~10 min)

- Repo → Settings → Secrets → add `GROQ_API_KEY`.
- The eval workflow (.github/workflows/evals.yml) switches from mock to
  real automatically; first real run → update `evals/baseline.json` if the
  numbers are better (same PR, reason in the description).

## 5. Submission (~2 h)

- [ ] Record the Loom (≤10 min): walk it as the Ledgerwise sales team —
      Leads (scores + sources), Email review, Inbox (takeover, rules in
      action), Calls, Content, GTM overview. Show one real reply handled.
- [ ] Finish `HOW_I_WORKED.md`: real eval numbers, cost table from the
      actual first run, incidents log.
- [ ] Merge the stack: PR #1 → #2 → #3 → #4 → #6.
- [ ] Flip the repo to public.
- [ ] Export the AI session(s) (unedited).
- [ ] Send: live URL (+ login if set), repo link, session export,
      HOW_I_WORKED.md, Loom.

## Improvement backlog (post-submission)

1. Deliverability & compliance PR: unsubscribe link + `List-Unsubscribe`
   header + `/unsubscribe` endpoint + OOO/autoresponder detection (planned
   next; eval cases feed the gate).
2. Contact discovery: Apify Business-leads enrichment into research.
3. Pre-call briefs generated automatically on booking.
4. Follow-up nudges: scheduled retry table, human-approved as always.
5. PostHog: production-side evals + lead→booked funnel analytics.
6. Durable execution (LangGraph checkpointer + interrupts) on a host that
   supports it — multi-day resumable flows.
