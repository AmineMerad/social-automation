"""Load brand guidelines, team notes, and bucket summaries for the LLM."""
from __future__ import annotations

from pathlib import Path

from core import db
from core.config import settings


def load_guidelines() -> str:
    path = settings.guidelines_path
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return ""


def load_team_notes() -> str:
    """Concatenate all markdown notes in brand/notes/."""
    notes_dir = settings.brand_notes_dir
    if not notes_dir.exists():
        return ""
    parts: list[str] = []
    for p in sorted(notes_dir.glob("*.md")):
        parts.append(f"### {p.stem}\n{p.read_text(encoding='utf-8').strip()}")
    return "\n\n".join(parts)


def bucket_summary(limit: int = 12) -> str:
    """Short summaries of ingested bucket assets for prompt context."""
    try:
        with db.Session() as s:
            assets = (
                s.query(db.BrandAsset)
                .order_by(db.BrandAsset.extracted_at.desc().nullslast(), db.BrandAsset.id.desc())
                .limit(limit)
                .all()
            )
    except Exception:
        return "(Bucket not initialised — run `python main.py init`.)"
    if not assets:
        return "(No bucket images ingested yet — run `python main.py bucket ingest`.)"

    lines: list[str] = []
    for a in assets:
        tags = a.tags or ""
        use = (a.use_cases or "")[:120]
        desc = (a.description or "")[:200]
        notes = f" Team note: {a.team_notes}" if a.team_notes else ""
        lines.append(
            f"- [asset #{a.id}] {a.filename}: {desc} "
            f"(tags: {tags}; reuse for: {use}){notes}"
        )
    return "\n".join(lines)


def brand_context_block() -> str:
    """Full context block injected into planning and caption prompts."""
    guidelines = load_guidelines()
    notes = load_team_notes()
    bucket = bucket_summary()

    parts = [
        f"Brand: {settings.brand_name}",
        f"Niche: {settings.niche}",
        f"Voice: {settings.brand_voice}",
        f"Audience: {settings.target_audience}",
        f"Colors: #{settings.brand_primary_hex}, #{settings.brand_secondary_hex}",
    ]
    if guidelines:
        parts.append(f"\n## Brand guidelines\n{guidelines}")
    if notes:
        parts.append(f"\n## Team notes\n{notes}")
    parts.append(f"\n## Image bucket (reference visuals)\n{bucket}")
    return "\n".join(parts)


def asset_detail(asset_id: int) -> str | None:
    with db.Session() as s:
        a = s.get(db.BrandAsset, asset_id)
        if not a:
            return None
        return (
            f"#{a.id} {a.filename}\n"
            f"Description: {a.description}\n"
            f"Colors: {a.colors}\n"
            f"Style: {a.visual_style}\n"
            f"Tags: {a.tags}\n"
            f"Use cases: {a.use_cases}\n"
            f"Team notes: {a.team_notes or '(none)'}"
        )
