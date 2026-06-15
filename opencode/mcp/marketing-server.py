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

PLATFORM_HELP = {
    "linkedin": "Professional, 600-1200 chars, 3-5 hashtags, image or document",
    "facebook": "Conversational, 300-800 chars, 2-4 hashtags, image/video/carousel, ends with question",
    "instagram": "Visual-first, 800-1500 chars, 5-10 hashtags, image/carousel/reel",
    "tiktok": "Short caption ≤300 chars, 9:16 video, 3-5 hashtags, trend-aware",
    "reddit": "Subreddit-aware, 1000-2000 chars text, or link/image post, no hashtags",
    "x": "Punchy ≤280 chars, opinionated, 0-2 hashtags, hook in first 5 words",
}

def _register_platform_tools():
    """Register one MCP tool per platform."""
    for platform, description in PLATFORM_HELP.items():
        tool_name = f"generate_{platform}_post"
        tool_desc = f"Generate a {platform.title()} post. {description}"

        schema = {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": f"The topic or angle for the {platform} post"},
            },
            "required": ["topic"],
        }

        if platform == "reddit":
            schema["properties"]["subreddit"] = {
                "type": "string", "description": "Target subreddit name (e.g., halalinvesting, fintech)",
            }
            schema["properties"]["post_type"] = {
                "type": "string", "enum": ["text", "link", "image"],
                "description": "Reddit post type",
            }
            schema["required"] = ["topic", "subreddit"]

        async def make_handler(plat):
            async def handler(topic: str, **kwargs) -> str:
                from core import llm
                try:
                    if plat in ("linkedin", "facebook", "instagram", "tiktok", "reddit"):
                        extra = ""
                        if plat == "reddit":
                            sub = kwargs.get("subreddit", "general")
                            ptype = kwargs.get("post_type", "text")
                            extra = f" [subreddit: r/{sub}, type: {ptype}]"
                        return llm.generate_single_caption(topic, plat) + extra
                    return llm.generate_platform_captions(topic).get(plat, f"No caption for {plat}")
                except Exception as e:
                    return f"Error generating {plat} post: {e}"

            return handler

        HANDLERS[tool_name] = make_handler(platform)
        TOOLS[tool_name] = {
            "name": tool_name,
            "description": tool_desc,
            "inputSchema": schema,
        }

_register_platform_tools()


@tool(
    "generate_video",
    "Generate a short video from a text prompt using Higgsfield (image-to-video with placeholder). Saves to assets/.",
    {
        "type": "object",
        "properties": {
            "prompt": {"type": "string", "description": "Video topic or visual description for the motion animation"},
            "model": {"type": "string", "description": "Higgsfield video model (default: from .env)"},
        },
        "required": ["prompt"],
    },
)
async def generate_video(prompt: str, model: str | None = None) -> str:
    from core import image_gen
    try:
        path = image_gen.generate_video_from_prompt(prompt, model=model)
        return f"Video saved to {path}"
    except Exception as e:
        return f"Video generation failed: {e}"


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
