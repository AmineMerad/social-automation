# Integrations

## Cloudflare R2

**Current (Phase 1)**

### Setup

1. Create an R2 bucket in Cloudflare dashboard (name defaults to `social-automation`)
2. Go to **R2 → Bucket → {bucket} → Settings** and note the public URL
3. Create an R2 API token (**R2 → Manage API Tokens**) with read/write permissions
4. Add to `.env`:

```env
R2_ACCOUNT_ID=your_cloudflare_account_id
R2_ACCESS_KEY=your_r2_access_key
R2_SECRET_KEY=your_r2_secret_key
R2_BUCKET_NAME=social-automation
R2_PUBLIC_URL=https://pub-xxxxx.r2.dev
R2_REGION=auto
```

### CLI Usage

```bash
# Upload a file
python main.py r2 upload brand/logo.png brand/bucket/logo.png

# List objects
python main.py r2 list brand/

# Delete an object
python main.py r2 delete brand/logo.png

# Sync entire directory
python main.py r2 sync generated/images/ generated/images/
```

### Key Prefixes

| Prefix | Purpose |
|--------|---------|
| `brand/` | Ingested brand reference assets |
| `generated/images/` | AI-generated images from Higgsfield |
| `generated/videos/` | (Future) AI-generated videos |

### Architecture

```
R2Client (boto3)
    ├── upload(key, data) → public URL
    ├── download(key, dest) → bytes/file
    ├── list(prefix) → [{key, size, modified}]
    ├── delete(key) → None
    └── sync_directory(local_dir, prefix) → count
```

### Fallback

If `R2_ACCESS_KEY` is not set, brand bucket operations fall back to local filesystem — no code changes needed for local-only development.

---

## OpenRouter Vision API

**Current (Phase 1)**

### Setup

1. Sign up at https://openrouter.ai and create an API key
2. Add to `.env`:

```env
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxx
OPENROUTER_VISION_MODEL=openai/gpt-4o
```

### Vision Workflow

1. Brand images are ingested locally by `brand_bucket.ingest_path()`
2. If `OPENROUTER_API_KEY` is set, `llm.describe_brand_image()` sends the image to OpenRouter
3. OpenRouter returns a structured JSON description (tags, description, colors, composition)
4. If OpenRouter is unavailable, falls back to Groq vision (`llama-3.2-11b-vision-preview`)

### Architecture

```
brand_bucket.ingest_path(path)
    └── llm.describe_brand_image(path)
        ├── OPENROUTER_API_KEY set → OpenRouterClient.describe_image()
        │       └── requests POST → openrouter.ai/api/v1/chat/completions
        │           └── JSON response → {"description", "tags", "colors", ...}
        └── fallback → Groq vision (original pipeline)
```

### Supported Models

| Model | Best For |
|-------|----------|
| `openai/gpt-4o` | General vision, detailed descriptions (default) |
| `anthropic/claude-3.5-sonnet` | Design analysis, brand aesthetics |
| `google/gemini-pro-vision` | Fast analysis, cost-effective |

---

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
