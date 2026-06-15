from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ── Platform status ──────────────────────────────────────────────────

class PlatformStatus(BaseModel):
    text: str | None = None
    status: str = "draft"  # draft | pending | publishing | published | failed | skipped
    post_url: str | None = None
    error: str | None = None
    published_at: str | None = None
    scheduled_at: str | None = None


# ── Post ─────────────────────────────────────────────────────────────

class PostResponse(BaseModel):
    id: int
    status: str  # computed: draft | video_ready | scheduled | published | failed
    created_at: str | None = None
    scheduled_for: str | None = None
    published_at: str | None = None
    topic: str | None = None
    caption: str | None = None
    image_path: str | None = None
    video_path: str | None = None
    video_url: str | None = None
    platforms: dict[str, PlatformStatus] = {}


class PostListResponse(BaseModel):
    data: list[PostResponse]
    meta: dict[str, Any]


class PostCreateRequest(BaseModel):
    topic: str
    scheduled_for: str | None = None


class PostUpdateRequest(BaseModel):
    scheduled_for: str | None = None
    caption: str | None = None
    platforms: dict[str, dict[str, str]] | None = None


# ── Video Generation ─────────────────────────────────────────────────

class VideoGenerateRequest(BaseModel):
    model: str | None = None


class VideoStatusResponse(BaseModel):
    data: dict[str, Any]


# ── Publishing ───────────────────────────────────────────────────────

class PublishRequest(BaseModel):
    platforms: list[str]
    scheduled_at: str | None = None


class SinglePublishRequest(BaseModel):
    scheduled_at: str | None = None


class PlatformResponse(BaseModel):
    id: str
    name: str
    connected: bool
    username: str | None = None


class PlatformListResponse(BaseModel):
    data: list[PlatformResponse]


# ── Scheduling ───────────────────────────────────────────────────────

class ScheduleRequest(BaseModel):
    scheduled_for: str
    platforms: list[str] | None = None


# ── Planning ─────────────────────────────────────────────────────────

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


# ── Brand Assets ─────────────────────────────────────────────────────

class AssetResponse(BaseModel):
    id: int
    filename: str
    tags: str | None = None
    description: str | None = None
    colors: str | None = None
    url: str | None = None


class AssetListResponse(BaseModel):
    data: list[AssetResponse]


# ── Stats ────────────────────────────────────────────────────────────

class StatsResponse(BaseModel):
    data: dict[str, Any]


# ── Error ────────────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    error: str
    code: str = "INTERNAL_ERROR"
    details: dict[str, Any] | None = None
