from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from api.auth import verify_token
from api.schemas import StatsResponse

router = APIRouter(prefix="/stats", tags=["stats"], dependencies=[Depends(verify_token)])


@router.get("")
def get_stats() -> StatsResponse:
    from core import db
    from core.config import settings

    with db.Session() as s:
        total = s.query(db.Post).count()

        published_this_month = s.query(db.Post).filter(
            db.Post.published_at >= datetime.now(timezone.utc).replace(day=1),
        ).count()

        now = datetime.now(timezone.utc)
        scheduled = s.query(db.Post).filter(
            db.Post.scheduled_for.isnot(None),
            db.Post.scheduled_for > now,
        ).count()

        drafts = s.query(db.Post).filter(
            db.Post.video_path.is_(None),
            db.Post.published_at.is_(None),
        ).count()

        failed = s.query(db.Post).filter(
            db.Post.published_at.is_(None),
            db.Post.video_path.isnot(None),
        ).count()

        next_post = s.query(db.Post).filter(
            db.Post.scheduled_for.isnot(None),
            db.Post.scheduled_for > now,
        ).order_by(db.Post.scheduled_for).first()

        plan = s.query(db.ContentPlan).filter_by(status="voting").order_by(
            db.ContentPlan.year.desc(), db.ContentPlan.month.desc()
        ).first()

        connected = 0
        try:
            from core.outstand_client import OutstandClient
            client = OutstandClient()
            connected = len(client.list_social_accounts())
        except Exception:
            pass

        plan_info = None
        if plan:
            approved = sum(1 for i in (plan.ideas or []) if i.status == "approved")
            plan_info = {
                "month": plan.month,
                "year": plan.year,
                "status": plan.status,
                "approved": approved,
                "needed": settings.posts_per_month,
            }

        return StatsResponse(data={
            "total_posts": total,
            "published_this_month": published_this_month,
            "scheduled": scheduled,
            "drafts": drafts,
            "failed": failed,
            "connected_platforms": connected,
            "next_scheduled": next_post.scheduled_for.isoformat() if next_post and next_post.scheduled_for else None,
            "current_plan": plan_info,
        })
