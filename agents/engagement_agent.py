"""Engagement agent — comment polling and AI reply generation.

Migrated from core/reply_agent.py as part of agent architecture.
Keeps the same public API for backward compatibility.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from agents.base import BaseAgent, AgentContext, AgentResult
from core import db, llm
from core.config import settings
from platforms.base import BasePublisher, Comment

log = logging.getLogger(__name__)


def process_post_comments(post: db.Post, publisher: BasePublisher,
                          platform_name: str, post_url: str) -> None:
    """Fetch comments for one post on one platform, reply to any we haven't."""
    if settings.auto_reply != "enabled":
        return
    try:
        comments = publisher.fetch_comments(post_url)
    except NotImplementedError:
        return
    except Exception as e:
        log.warning(f"fetch_comments failed for {platform_name}: {e}")
        return

    with db.Session() as s:
        seen = {
            c.comment_id: c for c in s.query(db.Comment).filter_by(
                post_id=post.id, platform=platform_name,
            ).all()
        }
        for c in comments:
            if c.comment_id in seen:
                continue
            if c.author.lower() in ("you", settings.brand_name.lower()):
                continue
            row = db.Comment(
                post_id=post.id, platform=platform_name,
                author=c.author, text=c.text, replied=False,
            )
            s.add(row)
            s.flush()

            try:
                reply = llm.generate_reply(
                    caption=post.caption or "",
                    author=c.author,
                    comment=c.text,
                )
            except Exception as e:
                log.exception(f"LLM reply gen failed: {e}")
                continue

            try:
                ok = publisher.reply(post_url, c, reply)
            except Exception as e:
                ok = False
                log.warning(f"Reply post failed: {e}")

            if ok:
                row.replied = True
                row.reply_text = reply
                row.replied_at = datetime.now(timezone.utc)
                log.info(f"✓ Replied on {platform_name} to {c.author}: {reply[:60]!r}")
        s.commit()


class EngagementAgent(BaseAgent):
    """Agent that polls comments and generates AI replies."""

    name = "engagement"

    async def plan(self, goal: str, context: AgentContext | None = None) -> dict:
        return {"goal": goal, "action": "poll_and_reply"}

    async def execute(self, plan: dict, context: AgentContext | None = None) -> dict:
        posts_replied = 0
        errors = []

        with db.Session() as s:
            published = s.query(db.Post).filter(
                (db.Post.posted_x.is_(True)) |
                (db.Post.posted_instagram.is_(True)) |
                (db.Post.posted_linkedin.is_(True)) |
                (db.Post.posted_tiktok.is_(True))
            ).all()

        publishers = _build_publishers()
        platforms_map = {
            "x": (publishers["x"], "post_url_x"),
            "instagram": (publishers["instagram"], "post_url_instagram"),
            "linkedin": (publishers["linkedin"], "post_url_linkedin"),
            "tiktok": (publishers["tiktok"], "post_url_tiktok"),
        }

        for post in published:
            for platform_name, (publisher, url_attr) in platforms_map.items():
                url = getattr(post, url_attr, None)
                if not url:
                    continue
                try:
                    process_post_comments(post, publisher, platform_name, url)
                    posts_replied += 1
                except Exception as e:
                    errors.append(str(e))
                    log.exception(f"Comment poll failed for {post.id}/{platform_name}: {e}")

        return {"posts_replied": posts_replied, "errors": errors}

    async def report(self, validated: dict) -> AgentResult:
        summary = f"Replied to comments on {validated.get('posts_replied', 0)} posts"
        if validated.get("errors"):
            summary += f" ({len(validated['errors'])} errors)"
        return AgentResult(
            success=not validated.get("errors"),
            data=validated,
            summary=summary,
        )


def _build_publishers() -> dict:
    """Build publisher instances for comment polling."""
    backend = (settings.publish_backend or "outstand").lower()
    if backend == "outstand":
        from platforms.outstand import OutstandPublisher
        return {
            "x": OutstandPublisher("x"),
            "instagram": OutstandPublisher("instagram"),
            "linkedin": OutstandPublisher("linkedin"),
            "tiktok": OutstandPublisher("tiktok"),
        }
    from platforms.linkedin import LinkedInPublisher
    from platforms.x_twitter import XPublisher
    from platforms.instagram import InstagramPublisher
    from platforms.tiktok import TikTokPublisher
    return {
        "x": XPublisher(),
        "instagram": InstagramPublisher(),
        "linkedin": LinkedInPublisher(),
        "tiktok": TikTokPublisher(),
    }
