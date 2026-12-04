from __future__ import annotations

from typing import Any

from pydantic import BaseModel


# ── Content plans ────────────────────────────────────────────────────

class IdeaResponse(BaseModel):
    id: int
    day: int | None = None
    title: str | None = None
    angle: str | None = None
    category: str | None = None
    rationale: str | None = None
    status: str
    vote_note: str | None = None
    post_id: int | None = None


class PlanResponse(BaseModel):
    id: int
    year: int
    month: int
    status: str
    ideas: list[IdeaResponse] = []
    ideas_count: int = 0
    approved_count: int = 0
    generated_count: int = 0


class PlanListResponse(BaseModel):
    data: list[dict[str, Any]]


class ProposeRequest(BaseModel):
    count: int | None = None


class VoteRequest(BaseModel):
    decision: str  # approve | reject
    note: str | None = None
