"""Content generator — caption drafts for Ledgerwise's own social content.

Captions only: no images, no publishing. Posts are drafts the team can
use; the plan flow is propose -> vote -> finalize -> generate captions.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from core import db, llm, planning
from core.config import settings

log = logging.getLogger(__name__)


def generate_one_post(topic: str, scheduled_for: datetime) -> db.Post:
    """Generate platform captions for one topic and save to DB."""
    log.info(f"Generating captions for {scheduled_for.date()}: {topic!r}")

    captions = llm.generate_platform_captions(topic)
    base_caption = captions.get("linkedin") or captions.get("instagram") or topic

    with db.Session() as s:
        post = db.Post(
            scheduled_for=scheduled_for,
            niche=settings.brand_name,
            caption=base_caption,
            x_text=captions.get("x"),
            linkedin_text=captions.get("linkedin"),
            instagram_caption=captions.get("instagram"),
            tiktok_caption=captions.get("tiktok"),
        )
        s.add(post)
        s.commit()
        s.refresh(post)
        log.info(f"✓ Post {post.id} drafted (captions only)")
        return post


def generate_month_from_plan(
    year: int | None = None,
    month: int | None = None,
) -> list[db.Post]:
    """Generate caption drafts only from approved ideas in the content plan."""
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

    log.info(f"✓ Drafted {len(scheduled)} caption sets from approved plan {year}-{month:02d}")
    return scheduled
