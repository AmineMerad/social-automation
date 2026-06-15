"""Content generator — orchestrates the full pipeline for one post:
  topic → platform-specific captions → image prompt → image.

This is what the monthly cron calls."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from core import db, image_gen, llm, planning
from core.config import settings

log = logging.getLogger(__name__)


def generate_one_post(topic: str, scheduled_for: datetime) -> db.Post:
    """Generate one post (all 4 platform variants + image) and save to DB."""
    log.info(f"Generating post for {scheduled_for.date()}: {topic!r}")

    # 1. Platform-specific captions
    captions = llm.generate_platform_captions(topic)
    base_caption = captions.get("linkedin") or captions.get("instagram") or topic

    # 2. Save a row first so we have an ID for the image file name
    with db.Session() as s:
        post = db.Post(
            scheduled_for=scheduled_for,
            niche=settings.niche or settings.brand_name,
            caption=base_caption,
            x_text=captions.get("x"),
            linkedin_text=captions.get("linkedin"),
            instagram_caption=captions.get("instagram"),
            tiktok_caption=captions.get("tiktok"),
        )
        s.add(post)
        s.commit()
        s.refresh(post)
        post_id = post.id

    # 3. Image prompt (derived from the base caption)
    image_prompt = llm.generate_image_prompt(base_caption)
    log.info(f"Image prompt: {image_prompt!r}")

    # 4. Generate image (+ optional TikTok video via Higgsfield)
    media = image_gen.generate_post_media(image_prompt, post_id)

    # 5. Update the row with asset paths
    with db.Session() as s:
        post = s.get(db.Post, post_id)
        post.image_path = str(media["master"])
        post.image_prompt = image_prompt
        if tiktok_vid := media.get("tiktok"):
            post.video_path = str(tiktok_vid)
        s.commit()
        s.refresh(post)
        assets = post.image_path
        if post.video_path:
            assets += f" + {Path(post.video_path).name}"
        log.info(f"✓ Post {post_id} ready: {assets}")
        return post


def generate_month(
    year: int | None = None,
    month: int | None = None,
    *,
    from_plan: bool = False,
) -> list[db.Post]:
    """Plan a month of content. Returns the list of generated posts.

    If from_plan=True, uses team-approved ideas from the content plan.
    Otherwise generates topics automatically (legacy path)."""
    if from_plan:
        return generate_month_from_plan(year, month)

    today = datetime.now(timezone.utc)
    if year is None or month is None:
        if today.month == 12:
            year, month = today.year + 1, 1
        else:
            year, month = today.year, today.month + 1

    log.info(f"Planning {year}-{month:02d} — {settings.posts_per_month} posts")
    topics = llm.generate_monthly_topics(settings.posts_per_month)
    if not topics:
        raise RuntimeError("Topic generation returned empty list — check LLM response")

    days_in_month = 30
    step = days_in_month / max(len(topics), 1)
    scheduled = []

    for i, (orig_day, title, angle) in enumerate(topics):
        day = min(int(i * step) + 1, 28)
        sched = datetime(year, month, day, settings.post_hour, settings.post_minute)
        topic_full = f"{title}. {angle}"
        post = generate_one_post(topic_full, sched)
        scheduled.append(post)

    log.info(f"✓ Generated {len(scheduled)} posts for {year}-{month:02d}")
    return scheduled


def generate_month_from_plan(
    year: int | None = None,
    month: int | None = None,
) -> list[db.Post]:
    """Generate posts only from approved ideas in the content plan."""
    today = datetime.now(timezone.utc)
    if year is None or month is None:
        if today.month == 12:
            year, month = today.year + 1, 1
        else:
            year, month = today.year, today.month + 1

    plan = planning.get_plan(year, month)
    if not plan:
        raise RuntimeError(
            f"No content plan for {year}-{month:02d}. "
            "Run: python main.py plan propose && vote && plan finalize"
        )
    if plan.status not in ("approved", "generated"):
        raise RuntimeError(
            f"Plan {year}-{month:02d} status is '{plan.status}'. "
            "Run `python main.py plan finalize` after approving enough ideas."
        )

    ideas = planning.approved_ideas_for_plan(plan)
    if not ideas:
        raise RuntimeError("No approved ideas in plan.")

    scheduled: list[db.Post] = []
    for idea in ideas:
        day = min(max(idea.day_of_month or 1, 1), 28)
        sched = datetime(year, month, day, settings.post_hour, settings.post_minute)
        topic_full = f"{idea.title}. {idea.angle}"
        if idea.rationale:
            topic_full += f" Context: {idea.rationale}"
        post = generate_one_post(topic_full, sched)

        with db.Session() as s:
            row = s.get(db.PostIdea, idea.id)
            row.post_id = post.id
            s.commit()

        scheduled.append(post)

    with db.Session() as s:
        p = s.get(db.ContentPlan, plan.id)
        p.status = "generated"
        s.commit()

    log.info(f"✓ Generated {len(scheduled)} posts from approved plan {year}-{month:02d}")
    return scheduled
