# CLI Commands

## Existing Commands (via `main.py`)

| Command | Description |
|---------|-------------|
| `init` | Create the database (SQLite, or Postgres via `DATABASE_URL`) and directories |
| `generate-month` | Plan and generate 15 posts for next month |
| `publish-now` | Publish all due posts |
| `poll-comments` | One-shot comment fetch + AI reply |
| `run` | Long-running scheduler |
| `preview <id>` | Show post details |
| `list` | List recent posts |
| `outstand-accounts` | List connected social accounts |
| `guidelines` | Show brand guidelines |
| `bucket ingest` | Extract image metadata from brand bucket |
| `bucket list` | List bucket assets |
| `bucket show <id>` | Show asset details |
| `bucket note <id> <text>` | Add team note to asset |
| `plan propose` | Propose monthly post ideas |
| `plan list` | List ideas for voting |
| `plan vote <id> <decision>` | Approve/reject an idea |
| `plan finalize` | Lock the plan |

## Platform-Specific Commands

| Command | Platform | Format | Media |
|---------|----------|--------|-------|
| `generate-post <topic> --platform linkedin` | LinkedIn | 600-1200 chars, professional | image, document |
| `generate-post <topic> --platform facebook` | Facebook | 300-800 chars, conversational | image, video, carousel |
| `generate-post <topic> --platform instagram` | Instagram | 800-1500 chars, storytelling | image, carousel, reel |
| `generate-post <topic> --platform tiktok` | TikTok | ≤300 chars, hook-driven | video, image |
| `generate-post <topic> --platform reddit --subreddit <name>` | Reddit | 1000-2000 chars, discussion | text, link, image |
| `generate-post <topic> --platform x` | X / Twitter | ≤280 chars, punchy | image |

## Agent Commands

| Command | Description |
|---------|-------------|
| `agent run <goal>` | Run any goal through the orchestrator |
| `agent status` | Show registered agents and health |

## Opencode Custom Commands (available when using with opencode)

| Command | Platform | Description |
|---------|----------|-------------|
| `generate-linkedin-post` | LinkedIn | Professional long-form, image/document, 3-5 hashtags |
| `generate-facebook-post` | Facebook | Conversational, image/video/carousel, ends with question |
| `generate-instagram-post` | Instagram | Visual-first, image/carousel/reel, 5-10 hashtags |
| `generate-tiktok-post` | TikTok | Short caption ≤300 chars, 9:16 video concept |
| `generate-reddit-post` | Reddit | Subreddit discussion, text/link/image, no hashtags |
| `generate-post` | Any | Generic — use --platform to target any platform |
| `research-topic` | — | Research trending angles and viral opportunities |
| `monthly-status` | — | Show content plan status


# CLI
python main.py generate-post "Halal ETFs explained" --platform linkedin --media image
python main.py generate-post "5 investing myths" --platform reddit --subreddit halalinvesting --media text
# Opencode custom commands
generate-linkedin-post "Why halal portfolios outperformed in Q2"
generate-reddit-post "What's the biggest misconception about halal investing?" --subreddit halalinvesting
generate-tiktok-post "POV: you just found out your 401k has riba" --media video