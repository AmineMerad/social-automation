"""Brand image bucket — ingest team visuals and extract fast metadata via vision.

Supports both local storage and Cloudflare R2 for team collaboration.
When R2 is configured, assets are uploaded there and vision analysis uses
OpenRouter (better models) instead of Groq.
"""
from __future__ import annotations

import hashlib
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from core import db, llm
from core.config import settings

log = logging.getLogger(__name__)

SUPPORTED = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

# R2 paths
R2_BRAND_PREFIX = "brand/"
R2_ASSETS_PREFIX = "generated/images/"

_r2: object | None = None


def _get_r2():
    global _r2
    if _r2 is None and settings.r2_access_key:
        from integrations.cloudflare import R2Client
        _r2 = R2Client()
    return _r2


def _file_hash(data: bytes) -> str:
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()[:16]


def _image_dims_from_bytes(data: bytes) -> tuple[int | None, int | None]:
    try:
        import io
        from PIL import Image
        with Image.open(io.BytesIO(data)) as img:
            return img.size
    except Exception:
        return None, None


def r2_bucket_path(filename: str) -> str:
    return f"{R2_BRAND_PREFIX}{filename}"


def ingest_path(source: Path, *, force: bool = False) -> db.BrandAsset | None:
    """Ingest one image: copy to R2 (or local), extract metadata, save to DB."""
    source = Path(source)
    if not source.exists():
        raise FileNotFoundError(source)
    if source.suffix.lower() not in SUPPORTED:
        log.warning(f"Skipping unsupported type: {source}")
        return None

    raw_bytes = source.read_bytes()
    file_hash = _file_hash(raw_bytes)
    filename = source.name

    # Check for existing by hash
    with db.Session() as s:
        existing = s.query(db.BrandAsset).filter_by(file_hash=file_hash).first()
        if existing and not force:
            log.info(f"Already ingested: {existing.filename} (#{existing.id})")
            return existing

    r2 = _get_r2()
    if r2:
        key = r2_bucket_path(filename)
        public_url = r2.upload(key, raw_bytes)
        dest_path = str(public_url)
        log.info(f"Uploaded to R2: {public_url}")
    else:
        settings.bucket_dir.mkdir(parents=True, exist_ok=True)
        dest = settings.bucket_dir / filename
        if source.resolve() != dest.resolve():
            shutil.copy2(source, dest)
        dest_path = str(dest.resolve())

    w, h = _image_dims_from_bytes(raw_bytes)
    meta = llm.describe_brand_image(source)

    with db.Session() as s:
        if existing and force:
            asset = existing
        else:
            asset = db.BrandAsset(file_path=str(dest.resolve()))
            s.add(asset)

        asset.filename = dest.name
        asset.file_hash = file_hash
        asset.description = meta.get("description", "")
        asset.colors = ", ".join(meta.get("colors", [])) if isinstance(meta.get("colors"), list) else meta.get("colors", "")
        asset.tags = ", ".join(meta.get("tags", [])) if isinstance(meta.get("tags"), list) else meta.get("tags", "")
        asset.use_cases = meta.get("use_cases", "")
        asset.visual_style = meta.get("visual_style", "")
        asset.width = w
        asset.height = h
        asset.extracted_at = datetime.now(timezone.utc)
        s.commit()
        s.refresh(asset)
        log.info(f"✓ Ingested bucket asset #{asset.id}: {asset.filename}")
        return asset


def ingest_directory(path: Path | None = None, *, force: bool = False) -> list[db.BrandAsset]:
    """Ingest all images in a directory (defaults to brand/bucket/)."""
    root = Path(path) if path else settings.bucket_dir
    if not root.exists():
        root.mkdir(parents=True, exist_ok=True)
        log.info(f"Created empty bucket at {root} — drop images there and re-run.")
        return []

    assets: list[db.BrandAsset] = []
    for p in sorted(root.iterdir()):
        if p.is_file() and p.suffix.lower() in SUPPORTED:
            a = ingest_path(p, force=force)
            if a:
                assets.append(a)
    return assets


def list_assets(limit: int = 50) -> list[db.BrandAsset]:
    with db.Session() as s:
        return (
            s.query(db.BrandAsset)
            .order_by(db.BrandAsset.id.desc())
            .limit(limit)
            .all()
        )


def set_team_note(asset_id: int, note: str) -> db.BrandAsset | None:
    with db.Session() as s:
        asset = s.get(db.BrandAsset, asset_id)
        if not asset:
            return None
        asset.team_notes = note.strip()
        s.commit()
        s.refresh(asset)
        return asset
