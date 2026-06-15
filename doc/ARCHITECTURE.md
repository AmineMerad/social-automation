# Architecture

## Current State

The project is a Python-based social media automation pipeline that generates monthly content (15 posts/month) using Groq (text) + Higgsfield (images/video), publishes across Instagram, X, LinkedIn, TikTok via the Outstand API, and replies to comments with AI.

### Layer Diagram

```
generate-month  →  SQLite (posts + captions + image paths)
       ↓
scheduler (every 15 min)  →  Outstand API  →  IG / X / LI / TikTok
       ↓
reply_agent  →  fetch comments  →  Groq reply  →  post reply
```

### Directory Layout (current)

| Path | What |
|------|------|
| `core/config.py` | pydantic-settings config from `.env` |
| `core/db.py` | SQLAlchemy models (Post, Comment, BrandAsset, ContentPlan, PostIdea) |
| `core/llm.py` | Groq wrapper for all LLM calls |
| `core/prompts.py` | All LLM prompt templates |
| `core/content_generator.py` | Monthly content pipeline |
| `core/image_gen.py` | Higgsfield image + video generation |
| `core/planning.py` | Content planning and team voting |
| `core/scheduler.py` | APScheduler for publish + comment jobs |
| `core/reply_agent.py` | AI comment reply loop |
| `core/brand_context.py` | Brand guidelines + bucket context for prompts |
| `core/brand_bucket.py` | Vision-based brand image ingestion |
| `core/outstand_client.py` | Outstand REST API client |
| `platforms/base.py` | Abstract publisher interface |
| `platforms/outstand.py` | Outstand unified social API publisher |
| `platforms/*.py` | Legacy Playwright publishers |
| `main.py` | Typer CLI entry point |

## Target Architecture

The project is being transformed into a **CLI marketing agent** that layers on top of opencode via MCP protocol.

```
opencode (Go TUI/CLI)
    │ MCP Protocol
    ▼
social-automation/ (Python MCP Server)
    ├── agents/          # Agent orchestration
    │   ├── base.py      # BaseAgent ABC
    │   ├── orchestrator.py
    │   ├── content_strategy.py
    │   ├── research_agent.py
    │   ├── generation_agent.py
    │   ├── engagement_agent.py
    │   └── whatsapp_agent.py
    ├── integrations/    # External service integrations
    │   ├── whatsapp/ (Twilio)
    │   └── apify/ (scrapers)
    ├── opencode/        # MCP server + custom commands
    │   ├── mcp/marketing-server.py
    │   └── commands/*.md
    ├── core/            # Core domain logic (kept, slimmed)
    └── doc/             # HARD RULE: every change documented
```

### Agent Architecture

Each agent follows a **Goal → Context → Tools → Output** cycle:

```
┌───────────────────────────────┐
│           Agent               │
│  ┌─────────────────────────┐  │
│  │  Goal (from orchestrator)│  │
│  ├─────────────────────────┤  │
│  │  Context (memory +      │  │
│  │  brand + research data) │  │
│  ├─────────────────────────┤  │
│  │  Tools:                 │  │
│  │  - LLM (Groq)          │  │
│  │  - Search (Apify)      │  │
│  │  - Publish (Outstand)  │  │
│  │  - DB (SQLite)         │  │
│  │  - Filesystem          │  │
│  ├─────────────────────────┤  │
│  │  Output (post, reply,   │  │
│  │  research note, alert)  │  │
│  └─────────────────────────┘  │
└───────────────────────────────┘
```

**Agent catalog:**

| Agent | Role | Tools Used |
|-------|------|------------|
| **Orchestrator** | Receives goals, decomposes into sub-tasks, routes to agents | All agents |
| **Content Strategy** | Proposes ideas, plans monthly calendar | LLM (Groq), Brand Context |
| **Research** | Scrapes competitors, finds trends, viral angles | Apify, Web Search, LLM |
| **Generation** | Writes captions, creates image prompts, media | LLM (Groq), Higgsfield |
| **Publishing** | Schedules and publishes posts | Outstand API, DB |
| **Engagement** | Polls comments, replies, handles DMs | Outstand, WhatsApp, LLM |
| **Analytics** | Collects engagement metrics, identifies top performers | Outstand, DB, LLM |
| **WhatsApp Inbound** | Handles incoming WhatsApp messages | Twilio/WhatsApp API |

### Key Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| WhatsApp library | Twilio | Reliable, no browser dependency |
| Agent framework | Custom (no library) | Full control, simple, matches pattern |
| MCP protocol | stdio transport | Simplest config with opencode |
| opencode integration | Layer on top (config + MCP) | No Go fork maintenance |
| Agent communication | Shared DB table | Zero infrastructure |
| Research caching | SQLite + TTL | No Redis dependency |
| Documentation | ADRs in `doc/` | Trace decisions, onboarding |
| Async pattern | asyncio | Compatible with FastAPI webhooks |
