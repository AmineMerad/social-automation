"""Comment reply agent.

For every published post, fetch new comments and use the LLM to generate
a reply. Stores the comment + reply in the DB so we never reply twice.
"""
from __future__ import annotations

import logging
from datetime import datetime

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
        # Track which comment_ids we've already seen for this post+platform
        seen = {
            c.comment_id: c for c in s.query(db.Comment).filter_by(
                post_id=post.id, platform=platform_name,
            ).all()
        }
        for c in comments:
            if c.comment_id in seen:
                continue
            # Don't reply to our own comments (author is "you" / "you")
            if c.author.lower() in ("you", settings.brand_name.lower()):
                continue
            # Save the comment first (mark replied=False)
            row = db.Comment(
                post_id=post.id, platform=platform_name,
                author=c.author, text=c.text, replied=False,
            )
            s.add(row)
            s.flush()

            # Generate the reply
            try:
                reply = llm.generate_reply(
                    caption=post.caption or "",
                    author=c.author,
                    comment=c.text,
                )
            except Exception as e:
                log.exception(f"LLM reply gen failed: {e}")
                continue

            # Try to post the reply
            try:
                ok = publisher.reply(post_url, c, reply)
            except Exception as e:
                ok = False
                log.warning(f"Reply post failed: {e}")

            if ok:
                row.replied = True
                row.reply_text = reply
                row.replied_at = datetime.utcnow()
                log.info(f"✓ Replied on {platform_name} to {c.author}: {reply[:60]!r}")
        s.commit()
