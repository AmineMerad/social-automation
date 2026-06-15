# Agents

## BaseAgent Protocol

All agents inherit from `agents.base.BaseAgent` and follow this lifecycle:

```python
class BaseAgent:
    name: str

    async def run(self, goal: str, context: dict | None = None) -> AgentResult:
        """
        1. plan(goal, context) — decompose goal into steps
        2. execute(plan) — run each step with tools
        3. validate(result) — check output quality
        4. report(result) — return structured output
        """
```

## Agent Catalog

### OrchestratorAgent

Receives high-level goals, decomposes into sub-tasks, routes to registered agents, and collects results.

- **File**: `agents/orchestrator.py`
- **Capabilities**: goal decomposition, task routing, result aggregation
- **Communication**: agents communicate via shared context dict, not direct calls

### ContentStrategyAgent

Proposes monthly post ideas based on brand context, bucket assets, and research data.

- **Status**: Migrating from `core/planning.py`
- **Capabilities**: idea proposal, category diversity, day distribution

### ResearchAgent

Scrapes competitors, finds trending topics, and surfaces viral angles.

- **Status**: Planned — needs Apify integration (Phase 3)
- **Capabilities**: competitor analysis, trend detection, hashtag research, SaaS promotion opportunity finder

### GenerationAgent

Writes captions, creates image prompts, and produces media assets.

- **Status**: Migrating from `core/content_generator.py`
- **Capabilities**: platform-specific caption writing, image prompt generation, media coordination

### PublishingAgent

Schedules and publishes posts across all platforms via Outstand.

- **Status**: Migrating from `core/scheduler.py` + `platforms/outstand.py`
- **Capabilities**: post scheduling, platform publishing, status tracking

### EngagementAgent

Polls comments, generates AI replies, and handles inbound messages.

- **Status**: Migrated from `core/reply_agent.py` (removed)
- **Capabilities**: comment fetching, reply generation, duplicate detection

### AnalyticsAgent

Collects engagement metrics and identifies top-performing content.

- **Status**: Planned
- **Capabilities**: performance tracking, trend analysis, feedback for content strategy

### WhatsAppInboundAgent

Handles incoming WhatsApp messages, classifies intent, and routes to orchestrator.

- **Status**: Planned — needs Twilio integration (Phase 2)
- **Capabilities**: message classification, command parsing, response generation
