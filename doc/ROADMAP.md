# Roadmap

## Phase 1: Foundation (Current — Week 1-2)

Goal: Establish documentation, agent framework, and MCP layer without breaking existing functionality.

| Step | Task | Status |
|------|------|--------|
| 1.1 | Create `doc/` directory and all template docs | ✅ |
| 1.2 | Create `agents/` package with `BaseAgent` | |
| 1.3 | Create `agents/orchestrator.py` — basic goal decomposition | |
| 1.4 | Move `reply_agent.py` → `agents/engagement_agent.py` | ✅ |
| 1.5 | Create `.opencode.json` | |
| 1.6 | Create basic MCP server with agent tools | |
| 1.7 | Create opencode custom commands | |
| 1.8 | Update `main.py` with `agent` subcommand group | |

## Phase 2: WhatsApp Integration (Week 3-4)

Goal: Two-way WhatsApp communication with the agent.

- Twilio client and message classification
- WhatsApp agent for inbound message routing
- FastAPI webhook server for Twilio
- Docker compose update for webhook service

## Phase 3: Apify Research (Week 5-6)

Goal: Data-driven content research enriching all generation.

- Apify client and scraper modules
- Research agent for trend detection
- Research context injection into generation pipeline

## Phase 4: Full Agent Orchestration (Week 7-8)

Goal: Multi-agent system with all agents operational.

- Content Strategy, Generation, Publishing, Analytics agents
- Parallel agent execution in orchestrator
- Shared memory via DB table

## Phase 5: Viral Features & Polish (Week 9-10)

Goal: Viral idea discovery, analytics feedback loop, production hardening.

- Viral idea pipeline
- Analytics feedback → content strategy
- Automated monthly reports via WhatsApp

## Phase 6: Opencode Fork (Month 3+, Optional)

Goal: Full opencode fork as `marketing-agent` binary.

- Fork and rebrand opencode
- Embed Python MCP server in Go binary
- Marketing-specific built-in commands
- Publishing-specific permission model
