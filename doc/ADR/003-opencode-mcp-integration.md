# ADR-003: Opencode MCP Integration

## Status

Accepted

## Context

The user wants this project to be usable as a CLI agent, potentially forked on top of opencode. We need a way to expose the agent system as tools that opencode (or any MCP-compatible client) can call.

## Decision

Layer on top of opencode via the Model Context Protocol (MCP) using stdio transport:

1. Create a Python MCP server (`opencode/mcp/marketing-server.py`)
2. The server registers each agent capability as an MCP tool
3. opencode connects via its `mcpServers` config in `.opencode.json`
4. No Go fork needed — opencode remains upstream, we're a configuration layer

## Rationale

- MCP is a standard protocol — works with any MCP client, not just opencode
- No Go fork maintenance burden
- Immediate interoperability with opencode's CLI and TUI
- stdio transport is simplest to configure (no network, no auth)

## Consequences

- Requires opencode >= 0.1.0 with MCP support
- MCP server runs as a subprocess of opencode
- Tools are synchronous (blocking) via stdio unless async transport is supported
- Environment variables must be forwarded to MCP server process

## Future

When the project is mature, consider forking opencode's Go code and embedding the Python MCP server as a subprocess, providing a single `marketing-agent` binary.
