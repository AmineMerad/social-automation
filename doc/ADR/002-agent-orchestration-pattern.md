# ADR-002: Agent Orchestration Pattern

## Status

Proposed

## Context

The project needs to support multiple AI agents (content strategy, generation, research, publishing, engagement) that work together to produce marketing content. Agents must communicate, share context, and coordinate without tight coupling.

## Decision

Use a hierarchical orchestration pattern with a shared context dictionary:

1. **Orchestrator Agent** receives a high-level goal
2. Decomposes goal into sub-tasks (plan step)
3. Routes sub-tasks to registered agent instances (execute step)
4. Each agent receives a goal + context and returns a result
5. Orchestrator collects results, validates, and reports

Key principles:
- **Agents are stateless** — state lives in DB/memory, not in agent objects
- **Communication is structured** — Pydantic models for inter-agent messages
- **Orchestrator is the only entry point** — agents never call each other directly
- **Each agent has exactly one capability** — single responsibility
- **Tools are injected, not imported** — dependency inversion via config

## Rationale

- Simple enough to implement without a framework
- Matches existing codebase patterns (single-responsibility modules)
- Easy to test (each agent in isolation)
- Easy to extend (new agent = new file + registration)

## Consequences

- Orchestrator becomes a potential bottleneck (mitigated by async)
- Agents must be idempotent (mitigated by stateless design)
- Context dict can grow large (mitigated by pruning after each step)

## Alternatives Considered

- LangChain/LangGraph: heavy dependency, overkill for this scope
- Message queue (Redis/RabbitMQ): too much infra for single-node
- Event bus: adds complexity without clear benefit for Phase 1
