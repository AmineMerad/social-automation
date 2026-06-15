---
name: social-automation
description: >-
  Guides work on the wasat social-automation pipeline — Groq captions, Together
  AI images, Playwright/API publishing to Instagram, X, LinkedIn, TikTok, and
  AI comment replies. Use when editing this repo, fixing platform publishers,
  changing brand voice, running the CLI, or extending the content scheduler.
disable-model-invocation: true
---

# Social Automation (wasat)

AI-powered social media pipeline: generates ~15 on-brand posts/month, publishes
across four platforms via **Outstand API**. Stack: **Python 3**, **Groq** (text),
**Higgsfield** (images + TikTok video), **Outstand** (unified publishing),
**SQLAlchemy + SQLite**, **Typer** CLI, **APScheduler**.

## Architecture

```
main.py (Typer CLI)
    │
    ├── content_generator.py  → llm.py + image_gen.py (Higgsfield) → db.Post
    ├── scheduler.py          → platforms/outstand.py + reply_agent.py
    └── db.py                 → SQLite (Post, Comment)
```

| Path | Responsibility |
|------|----------------|
| `core/config.py` | Pydantic settings from `.env`; add new env vars here |
| `core/prompts.py` | **Edit first** to change brand voice / LLM behavior |
| `core/llm.py` | Groq wrapper — captions, image prompts, replies |
| `core/image_gen.py` | Higgsfield image + video generation |
| `core/outstand_client.py` | Outstand REST client (media upload, posts) |
| `platforms/outstand.py` | Outstand publisher (default backend) |
| `core/content_generator.py` | Monthly topic plan → 4 platform captions + image |
| `core/scheduler.py` | Publishes due posts; polls comments every 15 min |
| `core/reply_agent.py` | Fetch comments → LLM reply → post reply |
| `core/db.py` | `Post`, `Comment` models; `data/social.db` |
| `platforms/base.py` | `BasePublisher` contract: `login`, `post`, `fetch_comments`, `reply` |
| `platforms/{x_twitter,instagram,linkedin,tiktok}.py` | Legacy Playwright (`PUBLISH_BACKEND=playwright`) |
| `main.py` | CLI entry point |

## CLI commands

```bash
python main.py outstand-accounts # verify Outstand connected accounts
python main.py init              # create SQLite DB + dirs
python main.py generate-month    # plan + generate 15 posts (next month default)
python main.py preview <id>      # show platform variants for a post
python main.py list              # recent posts with publish status
python main.py publish-now       # one-shot publish pass
python main.py poll-comments     # one-shot comment fetch + reply
python main.py run               # long-running scheduler (Ctrl+C to stop)
```

Setup: `pip install -r requirements.txt`. Copy `.env.example` → `.env`.
Connect social accounts in the [Outstand dashboard](https://www.outstand.so), then
`python main.py outstand-accounts`.

## Common tasks

### Change brand voice or caption style

1. Edit `core/prompts.py` (`CAPTION_SYSTEM`, `CAPTION_USER_TEMPLATE`, reply prompts).
2. Brand defaults also live in `core/config.py` / `.env` (`NICHE`, `BRAND_VOICE`,
   `TARGET_AUDIENCE`).
3. Regenerate with `python main.py generate-month` — existing DB rows unchanged.

### Fix a failing platform post

1. Check `logs/` for Outstand error messages.
2. Run `python main.py outstand-accounts` — account still connected?
3. Check post status in Outstand dashboard.
4. Test with `python main.py publish-now`.

### Legacy Playwright fallback

Set `PUBLISH_BACKEND=playwright` in `.env` and restore platform credentials.
Run `scripts/*_login.py` for session cookies.

### Extend content pipeline

- Topic planning: `content_generator.py` (`generate_month`).
- Image sizing/crops: `image_gen.py`.
- Retry logic for flaky browser actions: `tenacity` (already a dependency).

## Conventions

- Python 3, `from __future__ import annotations`, module docstrings at top.
- Config: single `Settings` class in `core/config.py`; access via `settings`.
- DB access: `with db.Session() as s:` context manager; models in `core/db.py`.
- Platform code: implement `BasePublisher`; log via `self.log`.
- CLI: Typer commands in `main.py`; user output via `rich.console.Console`.
- Keep diffs minimal — match existing patterns; no drive-by refactors.

## Configuration (env var names only)

| Group | Variables |
|-------|-----------|
| AI text | `GROQ_API_KEY` |
| AI media | `HIGGSFIELD_API_KEY`, `HIGGSFIELD_API_SECRET`, `HIGGSFIELD_*_MODEL` |
| Publishing | `PUBLISH_BACKEND`, `OUTSTAND_API_KEY`, `OUTSTAND_ACCOUNTS` |
| Brand | `BRAND_NAME`, `NICHE`, `BRAND_VOICE`, `TARGET_AUDIENCE`, `BRAND_*_HEX`, `BRAND_FONT_*` |
| Schedule | `POSTS_PER_MONTH`, `POST_HOUR`, `POST_MINUTE`, `TIMEZONE` |
| Replies | `AUTO_REPLY` (disabled with Outstand until comment API wired) |
| Legacy Playwright | `X_API_*`, `INSTAGRAM_*`, `LINKEDIN_*`, `TIKTOK_*` |

Paths (defaults under repo root): `data/`, `assets/`, `logs/`.

## Gotchas

1. **Outstand accounts** must be connected in their dashboard before publishing.
2. **Higgsfield video** may fail on some models — set `HIGGSFIELD_VIDEO_ENABLED=false` to fallback to images.
3. **Rate limits** — ~1 post/day/platform max; pipeline schedules ~15/month.
4. **Comment auto-reply** disabled with Outstand backend by default.
5. **Never commit `.env`** — only `.env.example` belongs in git.

## Do not

- Commit API keys, passwords, or session storage files.
- Add heavy abstractions for one-off platform logic.
- Change `core/prompts.py` voice rules without user intent (brand-sensitive).
- Run high-frequency posting — risks account flags.
