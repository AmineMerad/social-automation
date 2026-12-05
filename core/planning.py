"""Monthly content planning — propose ideas, team vote, then generate posts."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from core import db, llm
from core.config import settings

log = logging.getLogger(__name__)


def _resolve_month(year: int | None, month: int | None) -> tuple[int, int]:
    today = datetime.now(timezone.utc)
    if year is None or month is None:
        if today.month == 12:
            return today.year + 1, 1
        return today.year, today.month + 1
    return year, month


def get_or_create_plan(year: int, month: int) -> db.ContentPlan:
    with db.Session() as s:
        plan = s.query(db.ContentPlan).filter_by(year=year, month=month).first()
        if plan:
            return plan
        plan = db.ContentPlan(year=year, month=month, status="voting")
        s.add(plan)
        s.commit()
        s.refresh(plan)
        return plan


def propose_ideas(year: int | None = None, month: int | None = None,
                  count: int | None = None) -> db.ContentPlan:
    """Generate post ideas for a month; store as proposed (awaiting votes)."""
    year, month = _resolve_month(year, month)
    n = count or settings.posts_per_month
    plan = get_or_create_plan(year, month)

    if plan.status == "generated":
        raise RuntimeError(
            f"Plan {year}-{month:02d} already generated. Create a new month or reset in DB."
        )

    # Clear previous proposed ideas if re-proposing
    with db.Session() as s:
        plan = s.get(db.ContentPlan, plan.id)
        for idea in list(plan.ideas):
            if idea.status == "proposed":
                s.delete(idea)
        s.commit()

    raw_ideas = llm.propose_post_ideas(n, year=year, month=month)

    with db.Session() as s:
        plan = s.get(db.ContentPlan, plan.id)
        plan.status = "voting"
        for item in raw_ideas:
            refs = item.get("reference_asset_ids") or []
            if isinstance(refs, list):
                refs_str = ",".join(str(x) for x in refs)
            else:
                refs_str = str(refs) if refs else ""
            idea = db.PostIdea(
                plan_id=plan.id,
                day_of_month=int(item.get("day", 1)),
                title=str(item.get("title", "")).strip(),
                angle=str(item.get("angle", "")).strip(),
                category=str(item.get("category", "")).strip(),
                rationale=str(item.get("rationale", "")).strip(),
                reference_asset_ids=refs_str,
                status="proposed",
            )
            s.add(idea)
        s.commit()
        s.refresh(plan)

    log.info(f"✓ Proposed {len(raw_ideas)} ideas for {year}-{month:02d}")
    return plan


def add_idea(year: int | None, month: int | None, title: str, angle: str = "",
             category: str = "", day: int | None = None, rationale: str = "") -> db.PostIdea:
    """Add a human-written idea to a plan — the team's own suggestions belong
    in the same voting flow as the agent's proposals."""
    title = title.strip()
    if not title:
        raise ValueError("idea title is required")
    plan = get_or_create_plan(year, month)
    if plan.status == "generated":
        raise RuntimeError(f"Plan {plan.year}-{plan.month:02d} is already generated")
    with db.Session() as s:
        idea = db.PostIdea(
            plan_id=plan.id,
            day_of_month=day or 1,
            title=title,
            angle=angle.strip(),
            category=category.strip(),
            rationale=rationale.strip(),
            status="proposed",
        )
        s.add(idea)
        plan = s.get(db.ContentPlan, plan.id)
        plan.status = "voting"
        s.commit()
        s.refresh(idea)
        log.info(f"Human idea added to {plan.year}-{plan.month:02d}: {title[:60]}")
        return idea


def vote_idea(idea_id: int, decision: str, note: str = "") -> db.PostIdea:
    """Approve or reject a proposed idea."""
    decision = decision.lower()
    if decision not in ("approve", "reject", "approved", "rejected"):
        raise ValueError("decision must be approve or reject")

    status = "approved" if decision.startswith("approv") else "rejected"
    with db.Session() as s:
        idea = s.get(db.PostIdea, idea_id)
        if not idea:
            raise LookupError(f"No idea with id {idea_id}")
        idea.status = status
        idea.vote_note = note.strip() or None
        idea.voted_at = datetime.now(timezone.utc)
        s.commit()
        s.refresh(idea)
        log.info(f"Idea #{idea_id} → {status}")
        return idea


def finalize_plan(year: int | None = None, month: int | None = None) -> db.ContentPlan:
    """Lock plan after enough ideas are approved."""
    year, month = _resolve_month(year, month)
    with db.Session() as s:
        plan = s.query(db.ContentPlan).filter_by(year=year, month=month).first()
        if not plan:
            raise RuntimeError(f"No plan for {year}-{month:02d} — run plan propose first")
        decided = [i for i in plan.ideas if i.status != "rejected"]
        approved = [i for i in plan.ideas if i.status == "approved"]
        required = max(1, len(decided))
        if len(approved) < required:
            raise RuntimeError(
                f"Need {required} approved ideas (every non-rejected one), have {len(approved)}. "
                "Run `python main.py plan list` and vote on the rest."
            )
        plan.status = "approved"
        plan.finalized_at = datetime.now(timezone.utc)
        s.commit()
        s.refresh(plan)
        log.info(f"✓ Plan {year}-{month:02d} finalized with {len(approved)} ideas")
        return plan


def list_ideas(plan_id: int | None = None, status: str | None = None) -> list[db.PostIdea]:
    with db.Session() as s:
        q = s.query(db.PostIdea).order_by(db.PostIdea.day_of_month, db.PostIdea.id)
        if plan_id:
            q = q.filter_by(plan_id=plan_id)
        if status:
            q = q.filter_by(status=status)
        return q.all()


def get_plan(year: int | None = None, month: int | None = None) -> db.ContentPlan | None:
    from sqlalchemy.orm import selectinload
    year, month = _resolve_month(year, month)
    with db.Session() as s:
        plan = (
            s.query(db.ContentPlan)
            .options(selectinload(db.ContentPlan.ideas))
            .filter_by(year=year, month=month)
            .first()
        )
        return plan


def approved_ideas_for_plan(plan: db.ContentPlan) -> list[db.PostIdea]:
    with db.Session() as s:
        plan = s.get(db.ContentPlan, plan.id)
        return sorted(
            [i for i in plan.ideas if i.status == "approved"],
            key=lambda x: (x.day_of_month or 0, x.id),
        )
