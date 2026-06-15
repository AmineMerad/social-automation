"""MCP server exposing marketing agent tools.

Connects to opencode via stdio transport. Each tool wraps an agent capability.
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stderr,
)
log = logging.getLogger("mcp-marketing")

TOOLS: dict[str, dict] = {}
HANDLERS: dict[str, callable] = {}


def tool(name: str, description: str, input_schema: dict | None = None):
    """Decorator to register an MCP tool."""
    def decorator(fn):
        TOOLS[name] = {
            "name": name,
            "description": description,
            "inputSchema": input_schema or {"type": "object", "properties": {}},
        }
        HANDLERS[name] = fn
        return fn
    return decorator


# ── Tool implementations ─────────────────────────────────────────────

@tool(
    "generate_post_idea",
    "Generate a social media post idea for a given topic",
    {
        "type": "object",
        "properties": {
            "topic": {"type": "string", "description": "The topic or angle for the post"},
            "platform": {
                "type": "string",
                "enum": ["x", "linkedin", "instagram", "tiktok", "all"],
                "description": "Target platform",
            },
        },
        "required": ["topic"],
    },
)
async def generate_post_idea(topic: str, platform: str = "all") -> str:
    from core import llm
    captions = llm.generate_platform_captions(topic)
    if platform == "all":
        return json.dumps(captions, indent=2)
    return captions.get(platform, f"No caption for {platform}")


@tool(
    "monthly_status",
    "Show the current month's content plan status",
    {
        "type": "object",
        "properties": {
            "year": {"type": "integer", "description": "Year (default: current)"},
            "month": {"type": "integer", "description": "Month 1-12 (default: next month)"},
        },
    },
)
async def monthly_status(year: int | None = None, month: int | None = None) -> str:
    from core import planning, db
    today = datetime.now(timezone.utc)
    y = year or (today.year + 1 if today.month == 12 else today.year)
    m = month or (1 if today.month == 12 else today.month + 1)

    plan = planning.get_plan(y, m)
    if not plan:
        return f"No plan for {y}-{m:02d}. Run: python main.py plan propose"

    ideas = planning.list_ideas(plan_id=plan.id)
    approved = sum(1 for i in ideas if i.status == "approved")
    rejected = sum(1 for i in ideas if i.status == "rejected")
    proposed = sum(1 for i in ideas if i.status == "proposed")

    return (
        f"Plan {y}-{m:02d}: **{plan.status}**\n"
        f"- Approved: {approved}\n"
        f"- Proposed: {proposed}\n"
        f"- Rejected: {rejected}\n"
        f"- Needed: 15 for finalize\n"
    )


@tool(
    "publish_post",
    "Publish a post across all configured platforms",
    {
        "type": "object",
        "properties": {
            "post_id": {"type": "integer", "description": "The post ID to publish"},
        },
        "required": ["post_id"],
    },
)
async def publish_post(post_id: int) -> str:
    from core import db
    from core.scheduler import _build_publishers
    from datetime import datetime

    publishers = _build_publishers()
    with db.Session() as s:
        post = s.get(db.Post, post_id)
        if not post:
            return f"Post {post_id} not found"

        published = []
        skipped = []
        for platform_name, publisher in publishers.items():
            attr = f"posted_{platform_name}"
            if getattr(post, attr):
                skipped.append(platform_name)
                continue
            url = publisher.post(post)
            if url:
                setattr(post, attr, True)
                setattr(post, f"post_url_{platform_name}", url)
                post.published_at = datetime.now(timezone.utc)
                published.append(f"{platform_name}: {url}")
            else:
                published.append(f"{platform_name}: failed")
        s.commit()

    parts = [f"Post {post_id}: {len(published)} published", f"Skipped (already done): {skipped}"]
    return "\n".join(parts)


@tool(
    "list_posts",
    "List recent posts in the database",
    {
        "type": "object",
        "properties": {
            "limit": {"type": "integer", "description": "Number of posts to show"},
        },
    },
)
async def list_posts(limit: int = 10) -> str:
    from core import db
    with db.Session() as s:
        rows = s.query(db.Post).order_by(db.Post.id.desc()).limit(limit).all()
        results = []
        for r in rows:
            scheduled = r.scheduled_for.strftime("%Y-%m-%d") if r.scheduled_for else "-"
            status = ""
            for p in ("x", "instagram", "linkedin", "tiktok"):
                status += "✓" if getattr(r, f"posted_{p}") else "·"
            results.append(f"#{r.id} [{scheduled}] {status} {r.caption[:60] if r.caption else ''}")
        return "\n".join(results) if results else "No posts found"


# ── MCP Protocol Handler ─────────────────────────────────────────────

def handle_message(message: dict) -> dict | None:
    msg_type = message.get("type", "")
    msg_id = message.get("id")

    if msg_type == "initialize":
        return {
            "type": "initialized",
            "id": msg_id,
            "capabilities": {},
            "serverInfo": {
                "name": "marketing-agent-mcp",
                "version": "0.1.0",
            },
        }

    if msg_type == "listTools":
        return {
            "type": "toolList",
            "id": msg_id,
            "tools": list(TOOLS.values()),
        }

    if msg_type == "callTool":
        import asyncio
        name = message.get("name", "")
        args = message.get("arguments", {})
        handler = HANDLERS.get(name)
        if not handler:
            return {
                "type": "toolResult",
                "id": msg_id,
                "isError": True,
                "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
            }
        try:
            result = asyncio.run(handler(**args))
            return {
                "type": "toolResult",
                "id": msg_id,
                "content": [{"type": "text", "text": str(result)}],
            }
        except Exception as e:
            log.exception(f"Tool {name} failed")
            return {
                "type": "toolResult",
                "id": msg_id,
                "isError": True,
                "content": [{"type": "text", "text": f"Error: {e}"}],
            }

    return None


def main():
    """Read JSON-RPC messages from stdin, write responses to stdout."""
    log.info("MCP marketing server started")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
            response = handle_message(message)
            if response:
                sys.stdout.write(json.dumps(response) + "\n")
                sys.stdout.flush()
        except json.JSONDecodeError:
            log.warning(f"Invalid JSON received: {line[:200]}")
        except Exception as e:
            log.exception(f"Error handling message: {e}")


if __name__ == "__main__":
    main()
