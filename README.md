# wasat Social Automation

AI-powered social media pipeline. Generates a month of on-brand posts
(15/month), publishes them across **Instagram, X, LinkedIn, TikTok**,
and replies to comments with the same brand voice.

> Stack: Groq (text) + Higgsfield (images & video) + Outstand (publishing API).

---

## Quick start

```bash
# 1. install
cd social-automation
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. configure
cp .env.example .env
# fill in GROQ_API_KEY, HIGGSFIELD_API_KEY/SECRET, OUTSTAND_API_KEY, brand voice

# 3. connect social accounts in Outstand dashboard, then verify:
python main.py outstand-accounts

# 4. initialise the database
python main.py init

# 5. plan + generate this month's posts (Groq captions + Higgsfield media)
python main.py generate-month

# 6. preview one
python main.py preview 1

# 7. start the long-running scheduler (publishes via Outstand API)
python main.py run
```

### Monthly plan with team vote (recommended)

```bash
# 1. Edit brand/guidelines.md + drop reference images in brand/bucket/
python main.py bucket ingest          # vision extracts colors, tags, use cases
python main.py bucket list
python main.py bucket note 1 "Hero shot for Q3 campaign"

# 2. Agent proposes ideas → team votes
python main.py plan propose
python main.py plan list
python main.py plan vote 3 approve
python main.py plan vote 7 reject --note "too similar to last month"
python main.py plan finalize          # needs 15 approved ideas

# 3. Generate captions + media only from approved ideas
python main.py generate-month --from-plan
```

---

## Deploy on VPS (Docker)

No browser needed — the worker calls Higgsfield + Outstand over HTTPS.
A 1–2 GB VPS is enough.

**VPS — first time (Ubuntu 22.04/24.04):**

```bash
git clone <this-repo> /opt/social-automation && cd /opt/social-automation
cp .env.example .env   # fill in GROQ, HIGGSFIELD, OUTSTAND keys
chmod +x deploy/bootstrap.sh
sudo ./deploy/bootstrap.sh
```

**VPS — day-to-day:**

```bash
cd /opt/social-automation
docker compose logs -f
docker compose run --rm scheduler python main.py generate-month
docker compose run --rm scheduler python main.py list
docker compose restart
```

Persistent state lives in `./data` (SQLite), `./assets` (images/videos),
and `./logs`. See [plan.md](plan.md) for the full roadmap.

---

## Architecture

```
                 ┌─────────────────────┐
                 │ core/scheduler.py   │  ← runs every 15 min
                 └──────────┬──────────┘
                            │
       ┌────────────────────┼─────────────────────┐
       ▼                    ▼                     ▼
content_generator.py   Outstand API publisher    reply_agent (optional)
   - topic plan          - upload media          - fetch comments
   - captions (Groq)       post to 4 platforms   - LLM reply
   - image/video (HF)    - mark DB row
       │                    │                     │
       └────────►  core/db.py (SQLite)  ◄─────────┘
                       (Post, Comment)
```

## What lives where

| Path | What |
|---|---|
| `core/config.py` | Loads `.env`, central settings |
| `core/db.py` | SQLite models (`Post`, `Comment`) |
| `core/llm.py` | Groq wrapper (text generation) |
| `core/image_gen.py` | Higgsfield (images + TikTok video) |
| `core/outstand_client.py` | Outstand REST API client |
| `platforms/outstand.py` | Publish to IG / X / LI / TikTok via Outstand |
| `core/prompts.py` | All LLM prompt templates — **edit this to change voice** |
| `core/content_generator.py` | The "make 15 posts" pipeline |
| `core/scheduler.py` | APScheduler — runs the publish + comment jobs |
| `core/reply_agent.py` | AI comment reply loop |
| `platforms/base.py` | Abstract publisher interface |
| `platforms/*.py` | Legacy Playwright publishers (`PUBLISH_BACKEND=playwright`) |
| `main.py` | Typer CLI |

---

## Cost

- **Groq free tier** — captions + topic planning
- **Higgsfield** — pay-per-generation (images ~$0.09, video ~$0.13+)
- **Outstand** — ~$5/mo + $0.01/post (~$5–6/mo at 15 posts × 4 platforms)
- **VPS** — ~€3–5/mo (1 GB RAM sufficient)

---

## Things you WILL need to babysit

1. **Connect accounts in Outstand first.** Run `python main.py outstand-accounts`
   to verify before generating content.

2. **Higgsfield video model** — if TikTok video fails, set `HIGGSFIELD_VIDEO_ENABLED=false`
   to post images only, or update `HIGGSFIELD_VIDEO_MODEL` from the Higgsfield dashboard.

3. **Don't blast at high frequency.** 1 post / day per platform max.
   We schedule 15/month (~every 2 days) — fine.

4. **Comment auto-reply is off by default** with Outstand until we wire their
   comment API. Set `AUTO_REPLY=enabled` only with `PUBLISH_BACKEND=playwright`.

5. **Legacy Playwright** — still available via `PUBLISH_BACKEND=playwright` if needed.

---

## Tearing it down / migrating

If you want to graduate to official APIs later:
- **X** — set the 4 keys in `.env` and `python main.py run` automatically
  uses the API
- **Instagram** — set `META_ACCESS_TOKEN` + `INSTAGRAM_BUSINESS_ID` and the
  Graph API path kicks in
- **LinkedIn** — no public option; keep using Playwright
- **TikTok** — apply for Content Posting API access; rewrite
  `platforms/tiktok.py:post` to use the SDK
