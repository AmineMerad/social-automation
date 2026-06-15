from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query

from api.auth import verify_token
from api.schemas import (
    PostCreateRequest,
    PostListResponse,
    PostResponse,
    PostUpdateRequest,
    PublishRequest,
    ScheduleRequest,
    SinglePublishRequest,
    VideoGenerateRequest,
    VideoStatusResponse,
    PlatformResponse,
    PlatformListResponse,
    PlatformStatus,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/posts", tags=["posts"], dependencies=[Depends(verify_token)])


def _utc(dt: datetime | None) -> datetime | None:
    """Ensure datetime is offset-aware (assume UTC if naive)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _compute_post_status(post) -> str:
    """Derive post status from existing fields."""
    if _utc(post.published_at):
        return "published"
    posted = any([
        getattr(post, f"posted_{p}", False)
        for p in ("x", "instagram", "linkedin", "tiktok")
    ])
    if posted:
        return "published"
    if post.video_path and Path(post.video_path).exists():
        return "video_ready"
    sched = _utc(post.scheduled_for)
    if sched and sched > datetime.now(timezone.utc):
        return "scheduled"
    return "draft"


def _build_platforms(post) -> dict[str, PlatformStatus]:
    """Build per-platform status dict from PostPlatform records and legacy columns."""
    platforms: dict[str, PlatformStatus] = {}
    platform_configs = [
        ("x", "x_text", "posted_x", "post_url_x"),
        ("linkedin", "linkedin_text", "posted_linkedin", "post_url_linkedin"),
        ("instagram", "instagram_caption", "posted_instagram", "post_url_instagram"),
        ("tiktok", "tiktok_caption", "posted_tiktok", "post_url_tiktok"),
    ]

    existing = {}
    for pr in (post.platform_records or []):
        existing[pr.platform] = pr

    for plat_id, text_attr, posted_attr, url_attr in platform_configs:
        text = getattr(post, text_attr, None)
        posted = getattr(post, posted_attr, False)
        url = getattr(post, url_attr, None)

        pr = existing.get(plat_id)
        if pr:
            text = pr.text or text
            posted = pr.posted or posted
            url = pr.post_url or url

        if posted:
            status = "published"
        elif url and not posted:
            status = "publishing"
        else:
            status = "draft"

        platforms[plat_id] = PlatformStatus(
            text=text,
            status=status,
            post_url=url,
            error=pr.error if pr else None,
            published_at=_utc(pr.posted_at).isoformat() if pr and pr.posted_at else None,
            scheduled_at=_utc(post.scheduled_for).isoformat() if post.scheduled_for else None,
        )

    return platforms


def _post_to_response(post) -> PostResponse:
    return PostResponse(
        id=post.id,
        status=_compute_post_status(post),
        created_at=_utc(post.created_at).isoformat() if post.created_at else None,
        scheduled_for=_utc(post.scheduled_for).isoformat() if post.scheduled_for else None,
        published_at=_utc(post.published_at).isoformat() if post.published_at else None,
        topic=post.caption,
        caption=post.caption,
        image_path=post.image_path,
        video_path=post.video_path,
        video_url=None,  # R2 URL could be computed here
        platforms=_build_platforms(post),
    )


@router.get("")
def list_posts(
    status: str | None = Query(None),
    platform: str | None = Query(None),
    scheduled: bool | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    q: str | None = Query(None),
) -> PostListResponse:
    from core import db
    with db.Session() as s:
        query = s.query(db.Post).order_by(db.Post.id.desc())

        if q:
            query = query.filter(db.Post.caption.ilike(f"%{q}%"))
        if scheduled:
            now = datetime.now(timezone.utc)
            query = query.filter(
                db.Post.scheduled_for.isnot(None),
            )

        total = query.count()
        rows = query.offset((page - 1) * per_page).limit(per_page).all()

        data = [_post_to_response(p) for p in rows]

        if status:
            data = [p for p in data if p.status == status]
        if platform:
            data = [p for p in data if platform in p.platforms and p.platforms[platform].status != "draft"]

        return PostListResponse(
            data=data,
            meta={"page": page, "per_page": per_page, "total": total, "total_pages": max(1, (total + per_page - 1) // per_page)},
        )


@router.get("/{post_id}")
def get_post(post_id: int) -> PostResponse:
    from core import db
    with db.Session() as s:
        post = s.get(db.Post, post_id)
        if not post:
            raise HTTPException(404, "Post not found")
        return _post_to_response(post)


@router.post("", status_code=201)
def create_post(body: PostCreateRequest) -> PostResponse:
    from core import db, llm
    captions = llm.generate_platform_captions(body.topic)
    base_caption = captions.get("linkedin") or captions.get("instagram") or body.topic

    sched = None
    if body.scheduled_for:
        try:
            sched = datetime.fromisoformat(body.scheduled_for.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(422, f"Invalid datetime: {body.scheduled_for}")

    with db.Session() as s:
        post = db.Post(
            caption=base_caption,
            scheduled_for=sched,
            x_text=captions.get("x"),
            linkedin_text=captions.get("linkedin"),
            instagram_caption=captions.get("instagram"),
            tiktok_caption=captions.get("tiktok"),
        )
        s.add(post)
        s.commit()
        s.refresh(post)

        for plat_id, text_attr in [
            ("x", "x_text"), ("linkedin", "linkedin_text"),
            ("instagram", "instagram_caption"), ("tiktok", "tiktok_caption"),
        ]:
            text = getattr(post, text_attr, None)
            if text:
                pr = db.PostPlatform(post_id=post.id, platform=plat_id, text=text)
                s.add(pr)
        s.commit()
        s.refresh(post)

        return _post_to_response(post)


@router.patch("/{post_id}")
def update_post(post_id: int, body: PostUpdateRequest) -> PostResponse:
    from core import db
    with db.Session() as s:
        post = s.get(db.Post, post_id)
        if not post:
            raise HTTPException(404, "Post not found")

        if body.scheduled_for is not None:
            try:
                post.scheduled_for = datetime.fromisoformat(body.scheduled_for.replace("Z", "+00:00"))
            except ValueError:
                raise HTTPException(422, f"Invalid datetime: {body.scheduled_for}")
        if body.caption is not None:
            post.caption = body.caption
        if body.platforms:
            for plat_id, updates in body.platforms.items():
                if "text" in updates:
                    setattr(post, { "x": "x_text", "linkedin": "linkedin_text", "instagram": "instagram_caption", "tiktok": "tiktok_caption" }.get(plat_id, "caption"), updates["text"])
                pr = s.query(db.PostPlatform).filter_by(post_id=post_id, platform=plat_id).first()
                if pr and "text" in updates:
                    pr.text = updates["text"]

        s.commit()
        s.refresh(post)
        return _post_to_response(post)


@router.delete("/{post_id}", status_code=204)
def delete_post(post_id: int):
    from core import db
    with db.Session() as s:
        post = s.get(db.Post, post_id)
        if not post:
            raise HTTPException(404, "Post not found")

        published = [p for p in ("x", "instagram", "linkedin", "tiktok") if getattr(post, f"posted_{p}", False)]
        if published:
            raise HTTPException(409, f"Cannot delete post #{post_id} — already published on {', '.join(published)}")

        s.delete(post)
        s.commit()


@router.post("/{post_id}/generate-video", status_code=202)
def generate_video(post_id: int, body: VideoGenerateRequest | None = None) -> VideoStatusResponse:
    from core import db, image_gen
    model = body.model if body else None

    with db.Session() as s:
        post = s.get(db.Post, post_id)
        if not post:
            raise HTTPException(404, "Post not found")

    try:
        video_path = image_gen.generate_video_from_prompt(
            post.caption or post.x_text or "",
            model=model,
        )
    except Exception as e:
        log.error(f"Video generation failed for post {post_id}: {e}")
        raise HTTPException(500, f"Video generation failed: {e}")

    with db.Session() as s:
        post = s.get(db.Post, post_id)
        post.video_path = str(video_path)
        s.commit()

    return VideoStatusResponse(data={"status": "video_ready", "video_path": str(video_path)})


@router.get("/{post_id}/generation-status")
def generation_status(post_id: int) -> VideoStatusResponse:
    from core import db
    with db.Session() as s:
        post = s.get(db.Post, post_id)
        if not post:
            raise HTTPException(404, "Post not found")

        if post.video_path and Path(post.video_path).exists():
            return VideoStatusResponse(data={"status": "video_ready", "video_path": post.video_path})
        return VideoStatusResponse(data={"status": "draft"})


@router.post("/{post_id}/publish", status_code=202)
def publish_post(post_id: int, body: PublishRequest) -> PostResponse:
    from core import db, scheduler
    from core.config import settings

    if not body.platforms:
        raise HTTPException(422, "At least one platform required")

    with db.Session() as s:
        post = s.get(db.Post, post_id)
        if not post:
            raise HTTPException(404, "Post not found")

    publishers = scheduler._build_publishers()
    scheduled_at = None
    if body.scheduled_at:
        try:
            scheduled_at = datetime.fromisoformat(body.scheduled_at.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(422, f"Invalid datetime: {body.scheduled_at}")

    for plat in body.platforms:
        publisher = publishers.get(plat)
        if not publisher:
            log.warning(f"No publisher for platform: {plat}")
            continue

        with db.Session() as s:
            post = s.get(db.Post, post_id)
            attr = f"posted_{plat}"
            if getattr(post, attr):
                log.info(f"Post {post_id} already published on {plat}, skipping")
                continue

            if scheduled_at:
                post.scheduled_for = scheduled_at
                s.commit()
                continue

            url = publisher.post(post)
            if url:
                setattr(post, attr, True)
                setattr(post, f"post_url_{plat}", url)
                post.published_at = datetime.now(timezone.utc)
                log.info(f"✓ Published post {post_id} on {plat}: {url}")
            else:
                log.error(f"Failed to publish post {post_id} on {plat}")
            s.commit()

    with db.Session() as s:
        post = s.get(db.Post, post_id)
        return _post_to_response(post)


@router.post("/{post_id}/publish/{platform}", status_code=202)
def publish_to_platform(post_id: int, platform: str, body: SinglePublishRequest | None = None) -> PostResponse:
    return publish_post(post_id, PublishRequest(platforms=[platform], scheduled_at=body.scheduled_at if body else None))


@router.get("/{post_id}/publish-status")
def publish_status(post_id: int) -> PostResponse:
    return get_post(post_id)


@router.patch("/{post_id}/schedule")
def set_schedule(post_id: int, body: ScheduleRequest) -> PostResponse:
    from core import db
    try:
        sched = datetime.fromisoformat(body.scheduled_for.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(422, f"Invalid datetime: {body.scheduled_for}")

    with db.Session() as s:
        post = s.get(db.Post, post_id)
        if not post:
            raise HTTPException(404, "Post not found")
        post.scheduled_for = sched
        s.commit()
        s.refresh(post)
        return _post_to_response(post)


@router.delete("/{post_id}/schedule", status_code=200)
def unschedule_post(post_id: int) -> PostResponse:
    from core import db
    with db.Session() as s:
        post = s.get(db.Post, post_id)
        if not post:
            raise HTTPException(404, "Post not found")
        post.scheduled_for = None
        s.commit()
        s.refresh(post)
        return _post_to_response(post)


# ── Platform listing (lives here for convenience) ───────────────────

@router.get("/-/platforms", response_model=PlatformListResponse)
def list_platforms() -> PlatformListResponse:
    from core.outstand_client import OutstandClient, OutstandError
    connected_map: dict[str, dict] = {}

    try:
        client = OutstandClient()
        accounts = client.list_social_accounts()
        for a in accounts:
            net = (a.get("network") or "").lower()
            connected_map[net] = {"id": net, "connected": True, "username": a.get("username")}
    except (OutstandError, RuntimeError):
        pass

    all_platforms = [
        {"id": "x", "name": "X / Twitter"},
        {"id": "linkedin", "name": "LinkedIn"},
        {"id": "instagram", "name": "Instagram"},
        {"id": "tiktok", "name": "TikTok"},
        {"id": "facebook", "name": "Facebook"},
        {"id": "reddit", "name": "Reddit"},
    ]

    data = []
    for p in all_platforms:
        info = connected_map.get(p["id"], {})
        data.append(PlatformResponse(
            id=p["id"],
            name=p["name"],
            connected=info.get("connected", False),
            username=info.get("username"),
        ))

    return PlatformListResponse(data=data)
