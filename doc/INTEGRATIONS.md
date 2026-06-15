# Integrations

## WhatsApp (Twilio)

**Planned (Phase 2)**

### Pattern

```
WhatsApp ──→ Twilio Webhook ──→ whatsapp_agent.py ──→ orchestrator ──→ agent
                                                                │
                                                                ▼
                                                        Twilio API ←── response
```

### Architecture

- **Library**: `twilio` Python SDK
- **Webhook**: FastAPI endpoint at `/api/whatsapp/webhook`
- **Handler**: `integrations/whatsapp/handlers.py` classifies messages
- **Agent**: `agents/whatsapp_agent.py` routes to orchestrator

### Use Cases

- "Generate this week's posts" — trigger generation
- "What's scheduled?" — status query
- "Publish this now: {content}" — ad-hoc publish
- "Find trending topics" — research trigger
- "Approve idea #5" — vote from phone

## Apify Scrapers

**Planned (Phase 3)**

### Pattern

```
ResearchAgent ──→ apify/client.py ──→ Apify Actor ──→ scrape
       │                                             │
       ▼                                             ▼
    transformers.py ──→ structured context → LLM prompt
```

### Recommended Actors

| Actor | Purpose |
|-------|---------|
| `apify/google-trends-scraper` | Trending search terms by category |
| `apify/twitter-scraper` | Competitor tweets, trending hashtags |
| `apify/instagram-scraper` | Competitor content analysis |
| `apify/reddit-scraper` | Viral potential, community sentiment |
| `apify/web-scraper` | Custom scraping (blogs, news) |

### Caching

Research results cached in SQLite with TTL to avoid redundant API calls.

## Opencode MCP

**Current (Phase 1)**

### Pattern

```
opencode binary ──stdin/stdout──→ opencode/mcp/marketing-server.py
```

### Exposed Tools

- `generate_post_idea` — Generate a post idea for a topic/platform
- `research_trends` — Research trending topics via Apify
- `publish_post` — Publish a post across all platforms
- `whatsapp_notify` — Send WhatsApp notification
- `monthly_status` — Get current content plan status

## Future Integrations

- Slack / Telegram notifications
- Email campaigns
- RSS feed monitoring for industry news
