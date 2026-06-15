# ADR-001: Documentation-First Policy

## Status

Accepted

## Context

The project is being transformed from a single-purpose social automation tool into a multi-agent CLI marketing platform. With multiple developers, agents, and external integrations, design decisions must be traceable.

## Decision

All code changes MUST be accompanied by a corresponding update to a file in `doc/`. The `doc/` directory is the source of truth for:
- Architecture decisions (ADRs)
- Agent specifications
- Integration guides
- Command reference
- Data model documentation
- Build roadmap

## Rationale

- Prevents undocumented design drift
- Onboards new contributors faster
- Makes architectural decisions reviewable
- ADRs provide historical context for why decisions were made

## Consequences

- Slightly higher overhead per change (must update docs)
- CI should eventually check that `.py` diffs have corresponding `doc/` changes
- Outdated docs MUST be updated as part of the same PR/commit

## Implementation

The `doc/` directory was created in Phase 1 with the following structure:

```
doc/
├── README.md           # Index
├── ARCHITECTURE.md     # System architecture
├── AGENTS.md           # Agent specifications
├── INTEGRATIONS.md     # External integrations
├── COMMANDS.md         # CLI reference
├── DATA_MODEL.md       # Database schema
├── ROADMAP.md          # Build phases
└── ADR/                # Decision records
```
