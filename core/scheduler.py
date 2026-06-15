"""Scheduler — picks up due posts from the DB and publishes them.

Run as a long-lived process:
    python main.py run

It also spins up a comment-polling job that runs every 15 minutes.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

from core import db
from core.config import settings
from agents.engagement_agent import process_post_comments

log = logging.getLogger(__name__)


def _build_publishers() -> dict:
    backend = (settings.publish_backend or "outstand").lower()
    if backend == "outstand":
        from platforms.outstand import OutstandPublisher
        return {
            "x": OutstandPublisher("x"),
            "instagram": OutstandPublisher("instagram"),
            "linkedin": OutstandPublisher("linkedin"),
            "tiktok": OutstandPublisher("tiktok"),
        }
    # Legacy Playwright path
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


def _publish_due_posts():
    """Find all posts whose scheduled_for is in the past and not yet published."""
    now = datetime.now(timezone.utc)
    with db.Session() as s:
        due = s.query(db.Post).filter(
            db.Post.scheduled_for <= now,
        ).all()
        candidates = [p for p in due if not all([
            p.posted_x, p.posted_instagram, p.posted_linkedin, p.posted_tiktok,
        ])]

    if not candidates:
        log.debug("No due posts")
        return

    publishers = _build_publishers()
    use_outstand = (settings.publish_backend or "outstand").lower() == "outstand"

    for p in candidates:
        if use_outstand:
            try:
                publishers["x"].login()
            except Exception as e:
                log.warning(f"Outstand login check failed: {e}")
                continue

        for platform_name, publisher in publishers.items():
            attr = f"posted_{platform_name}"
            if getattr(p, attr):
                continue
            if not use_outstand:
                try:
                    publisher.login()
                except Exception as e:
                    log.warning(f"{platform_name} login skipped: {e}")
                    continue
            url = publisher.post(p)
            with db.Session() as s:
                post = s.get(db.Post, p.id)
                if url:
                    setattr(post, attr, True)
                    setattr(post, f"post_url_{platform_name}", url)
                    post.published_at = now
                s.commit()
        log.info(f"✓ Processed post {p.id}")


def _poll_comments():
    """For every published post, fetch new comments and reply with AI."""
    if settings.auto_reply != "enabled":
        return
    if (settings.publish_backend or "outstand").lower() == "outstand":
        log.debug("Comment polling skipped — Outstand comment API not wired yet")
        return

    with db.Session() as s:
        published = s.query(db.Post).filter(
            (db.Post.posted_x == True) |  # noqa: E712
            (db.Post.posted_instagram == True) |  # noqa: E712
            (db.Post.posted_linkedin == True) |  # noqa: E712
            (db.Post.posted_tiktok == True)  # noqa: E712
        ).all()

    publishers = _build_publishers()
    platforms_map = {
        "x": (publishers["x"], "post_url_x"),
        "instagram": (publishers["instagram"], "post_url_instagram"),
        "linkedin": (publishers["linkedin"], "post_url_linkedin"),
        "tiktok": (publishers["tiktok"], "post_url_tiktok"),
    }

    for p in published:
        for platform_name, (publisher, url_attr) in platforms_map.items():
            url = getattr(p, url_attr, None)
            if not url:
                continue
            try:
                process_post_comments(p, publisher, platform_name, url)
            except Exception as e:
                log.exception(f"Comment poll failed for {p.id}/{platform_name}: {e}")


def run_blocking():
    """Block forever, dispatching posts on schedule and polling comments."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    sched = BlockingScheduler(timezone=settings.timezone)
    sched.add_job(
        _publish_due_posts,
        IntervalTrigger(minutes=15),
        id="publish", max_instances=1, coalesce=True,
    )
    sched.add_job(
        _poll_comments,
        IntervalTrigger(minutes=15),
        id="comments", max_instances=1, coalesce=True,
    )
    log.info(
        "Scheduler started (backend=%s) — Ctrl+C to stop",
        settings.publish_backend,
    )
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("Scheduler stopped")
