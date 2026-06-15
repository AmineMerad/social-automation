# CLI Commands

## Existing Commands (via `main.py`)

| Command | Description |
|---------|-------------|
| `init` | Create SQLite database and directories |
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

## New Agent Commands (Phase 1+)

| Command | Description |
|---------|-------------|
| `agent run <goal>` | Run any goal through the orchestrator |
| `agent status` | Show agent system health |
| `generate-post <topic>` | Quick single-post generation |

## Opencode Custom Commands (Phase 1+)

Available when opened with opencode:

- `generate-post` — Generate a post for any topic
- `research-topic` — Research a topic for content ideas
- `monthly-status` — Show current month's content plan
