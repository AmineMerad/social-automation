from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form

from api.auth import verify_token
from api.schemas import AssetResponse, AssetListResponse
from core.config import settings

log = logging.getLogger(__name__)
router = APIRouter(prefix="/assets", tags=["assets"], dependencies=[Depends(verify_token)])


@router.get("")
def list_assets(tags: str | None = None, limit: int = 20) -> AssetListResponse:
    from core import db
    with db.Session() as s:
        q = s.query(db.BrandAsset).order_by(db.BrandAsset.id.desc())
        if tags:
            tag_list = [t.strip().lower() for t in tags.split(",") if t.strip()]
            for t in tag_list:
                q = q.filter(db.BrandAsset.tags.ilike(f"%{t}%"))
        assets = q.limit(limit).all()
        data = []
        for a in assets:
            data.append(AssetResponse(
                id=a.id,
                filename=a.filename,
                tags=a.tags,
                description=a.description,
                colors=a.colors,
                url=None,
            ))
        return AssetListResponse(data=data)


@router.post("/ingest", status_code=201)
async def ingest_asset(
    file: UploadFile = File(...),
    note: str | None = Form(None),
) -> AssetResponse:
    from core import brand_bucket

    if not file.filename:
        raise HTTPException(422, "File required")

    ext = Path(file.filename).suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(422, f"Unsupported image format: {ext}")

    content = await file.read()
    dest = settings.bucket_dir / file.filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)

    try:
        asset = brand_bucket.ingest_path(dest, force=True)
    except Exception as e:
        raise HTTPException(500, f"Ingest failed: {e}")

    if note:
        brand_bucket.set_team_note(asset.id, note)

    return AssetResponse(
        id=asset.id,
        filename=asset.filename,
        tags=asset.tags,
        description=asset.description,
        colors=asset.colors,
        url=None,
    )
