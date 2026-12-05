from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from api.auth import verify_token
from api.schemas import (PlanResponse, PlanListResponse, PlanCreateRequest,
                         ProposeRequest, VoteRequest, AddIdeaRequest, IdeaResponse)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/plans", tags=["plans"], dependencies=[Depends(verify_token)])


def _plan_to_response(plan) -> dict:
    ideas = sorted(plan.ideas or [], key=lambda i: (i.day_of_month or 0, i.id))
    approved = sum(1 for i in ideas if i.status == "approved")
    generated = sum(1 for i in ideas if i.post_id is not None)
    return {
        "id": plan.id,
        "year": plan.year,
        "month": plan.month,
        "status": plan.status,
        "ideas": [
            {
                "id": i.id,
                "day": i.day_of_month,
                "title": i.title,
                "angle": i.angle,
                "category": i.category,
                "rationale": i.rationale,
                "status": i.status,
                "vote_note": i.vote_note,
                "post_id": i.post_id,
            }
            for i in ideas
        ],
        "ideas_count": len(ideas),
        "approved_count": approved,
        "generated_count": generated,
    }


@router.get("")
def list_plans(year: int | None = None, status: str | None = None) -> PlanListResponse:
    from core import db
    with db.Session() as s:
        q = s.query(db.ContentPlan).order_by(db.ContentPlan.year.desc(), db.ContentPlan.month.desc())
        if year:
            q = q.filter_by(year=year)
        if status:
            q = q.filter_by(status=status)
        plans = q.all()
        return PlanListResponse(data=[_plan_to_response(p) for p in plans])


@router.post("", status_code=201)
def create_plan(body: PlanCreateRequest) -> PlanResponse:
    """Create (or get) a plan for a month. With propose_count > 0, the agent
    drafts that many ideas immediately — same capability as the CLI."""
    from core import planning
    try:
        if (body.propose_count or 0) > 0:
            planning.propose_ideas(year=body.year, month=body.month, count=body.propose_count)
        else:
            planning.get_or_create_plan(body.year, body.month)
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    from core import db
    with db.Session() as s:
        plan = (
            s.query(db.ContentPlan).filter_by(year=body.year, month=body.month).first()
        )
        return PlanResponse(**_plan_to_response(plan))


@router.get("/{plan_id}")
def get_plan(plan_id: int) -> PlanResponse:
    from core import db
    with db.Session() as s:
        plan = s.get(db.ContentPlan, plan_id)
        if not plan:
            raise HTTPException(404, "Plan not found")
        return PlanResponse(**_plan_to_response(plan))


@router.post("/{plan_id}/propose", status_code=201)
def propose_ideas(plan_id: int, body: ProposeRequest | None = None) -> PlanResponse:
    from core import planning
    from core import db

    with db.Session() as s:
        plan = s.get(db.ContentPlan, plan_id)
        if not plan:
            raise HTTPException(404, "Plan not found")

    try:
        planning.propose_ideas(year=plan.year, month=plan.month, count=body.count if body else None)
    except RuntimeError as e:
        raise HTTPException(409, str(e))

    with db.Session() as s:
        plan = s.get(db.ContentPlan, plan_id)
        return PlanResponse(**_plan_to_response(plan))


@router.post("/{plan_id}/finalize")
def finalize_plan(plan_id: int) -> PlanResponse:
    from core import planning
    from core import db

    with db.Session() as s:
        plan = s.get(db.ContentPlan, plan_id)
        if not plan:
            raise HTTPException(404, "Plan not found")

    try:
        planning.finalize_plan(year=plan.year, month=plan.month)
    except RuntimeError as e:
        raise HTTPException(409, str(e))

    with db.Session() as s:
        plan = s.get(db.ContentPlan, plan_id)
        return PlanResponse(**_plan_to_response(plan))


@router.post("/{plan_id}/generate", status_code=202)
def generate_from_plan(plan_id: int) -> dict:
    from core import content_generator
    from core import db

    with db.Session() as s:
        plan = s.get(db.ContentPlan, plan_id)
        if not plan:
            raise HTTPException(404, "Plan not found")

    try:
        posts = content_generator.generate_month_from_plan(year=plan.year, month=plan.month)
        return {"data": {"status": "generated", "generated_count": len(posts), "total": len(posts)}}
    except RuntimeError as e:
        raise HTTPException(409, str(e))


# ── Ideas (nested under /ideas) ─────────────────────────────────────

ideas_router = APIRouter(prefix="/ideas", tags=["ideas"], dependencies=[Depends(verify_token)])


@ideas_router.post("/plans/{plan_id}/add", status_code=201)
def add_idea(plan_id: int, body: AddIdeaRequest) -> IdeaResponse:
    """Manually add an idea to a plan — human-written suggestions vote in the
    same flow as the agent's proposals."""
    from core import planning, db

    with db.Session() as s:
        plan = s.get(db.ContentPlan, plan_id)
        if not plan:
            raise HTTPException(404, "Plan not found")
        year, month = plan.year, plan.month

    try:
        idea = planning.add_idea(year, month, body.title, angle=body.angle or "",
                                 category=body.category or "",
                                 day=body.day, rationale=body.rationale or "")
    except (RuntimeError, ValueError) as e:
        raise HTTPException(409 if isinstance(e, RuntimeError) else 422, str(e))

    return IdeaResponse(
        id=idea.id, day=idea.day_of_month, title=idea.title, angle=idea.angle,
        category=idea.category, rationale=idea.rationale, status=idea.status,
        vote_note=idea.vote_note, post_id=idea.post_id,
    )


@ideas_router.post("/{idea_id}/vote")
def vote_idea(idea_id: int, body: VoteRequest) -> IdeaResponse:
    from core import planning
    from core import db

    try:
        idea = planning.vote_idea(idea_id, body.decision, note=body.note or "")
    except (LookupError, ValueError) as e:
        raise HTTPException(422, str(e))

    return IdeaResponse(
        id=idea.id,
        day=idea.day_of_month,
        title=idea.title,
        angle=idea.angle,
        category=idea.category,
        rationale=idea.rationale,
        status=idea.status,
        vote_note=idea.vote_note,
        post_id=idea.post_id,
    )
