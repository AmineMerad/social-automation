"""SQLite models — tracks every post, every comment, every reply.
Run `python -m core.db` to initialise once."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, DateTime, Boolean, ForeignKey
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from core.config import settings

DB_PATH = settings.data_dir / "social.db"
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False, future=True)
Session = sessionmaker(bind=engine, future=True)
Base = declarative_base()


class Post(Base):
    """A generated post. Can be published on multiple platforms."""
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))
    scheduled_for = Column(DateTime, index=True)
    published_at = Column(DateTime, nullable=True)

    niche = Column(String, default=settings.niche)
    caption = Column(Text)              # base caption (platform variants derived)
    image_path = Column(String)         # local file path to generated image
    video_path = Column(String)         # local file path to TikTok/Reels video
    image_prompt = Column(Text)
    outstand_post_id = Column(String)   # last Outstand post id (if applicable)

    # Platform-specific overrides
    x_text = Column(Text)               # twitter-specific (often shorter)
    linkedin_text = Column(Text)        # linkedin-specific (often longer/pro)
    instagram_caption = Column(Text)
    tiktok_caption = Column(Text)

    # Status flags per platform
    posted_x = Column(Boolean, default=False)
    posted_instagram = Column(Boolean, default=False)
    posted_linkedin = Column(Boolean, default=False)
    posted_tiktok = Column(Boolean, default=False)

    post_url_x = Column(String)
    post_url_instagram = Column(String)
    post_url_linkedin = Column(String)
    post_url_tiktok = Column(String)

    comments = relationship("Comment", back_populates="post", cascade="all, delete-orphan")

    # Polymorphic platform records for extensibility (replaces per-platform columns)
    platform_records = relationship("PostPlatform", back_populates="post", cascade="all, delete-orphan")


class PostPlatform(Base):
    """Polymorphic platform record — one row per platform per post.

    Replaces per-platform columns (posted_x, x_text, post_url_x, etc.).
    New platforms (WhatsApp, Telegram, etc.) add rows here without schema changes.
    """
    __tablename__ = "post_platforms"

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("posts.id"), index=True, nullable=False)
    platform = Column(String, index=True, nullable=False)  # x, linkedin, instagram, tiktok, whatsapp, etc.

    text = Column(Text)
    posted = Column(Boolean, default=False)
    post_url = Column(String)
    error = Column(Text, nullable=True)
    posted_at = Column(DateTime, nullable=True)

    post = relationship("Post", back_populates="platform_records")


class Comment(Base):
    """A comment on one of our posts."""
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("posts.id"), index=True)
    platform = Column(String, index=True)   # x, instagram, linkedin, tiktok
    author = Column(String)
    text = Column(Text)
    fetched_at = Column(DateTime, default=datetime.now(timezone.utc))
    replied = Column(Boolean, default=False)
    reply_text = Column(Text, nullable=True)
    replied_at = Column(DateTime, nullable=True)

    post = relationship("Post", back_populates="comments")


class BrandAsset(Base):
    """Reference image in the brand bucket — team drops files, agent reads metadata."""
    __tablename__ = "brand_assets"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))
    extracted_at = Column(DateTime, nullable=True)

    filename = Column(String, index=True)
    file_path = Column(String, unique=True)
    file_hash = Column(String, index=True)

    description = Column(Text)
    colors = Column(Text)           # comma-separated hex or color names
    tags = Column(Text)             # comma-separated
    use_cases = Column(Text)        # when to reuse this visual
    visual_style = Column(Text)
    team_notes = Column(Text)       # manual context from the team

    width = Column(Integer)
    height = Column(Integer)


class ContentPlan(Base):
    """Monthly content plan — ideas are proposed, voted, then generated."""
    __tablename__ = "content_plans"

    id = Column(Integer, primary_key=True)
    year = Column(Integer, index=True)
    month = Column(Integer, index=True)
    status = Column(String, default="voting")  # voting | approved | generated
    created_at = Column(DateTime, default=datetime.now(timezone.utc))
    finalized_at = Column(DateTime, nullable=True)

    ideas = relationship("PostIdea", back_populates="plan", cascade="all, delete-orphan")


class PostIdea(Base):
    """A proposed post idea awaiting team vote before content generation."""
    __tablename__ = "post_ideas"

    id = Column(Integer, primary_key=True)
    plan_id = Column(Integer, ForeignKey("content_plans.id"), index=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))
    voted_at = Column(DateTime, nullable=True)

    day_of_month = Column(Integer)
    title = Column(String)
    angle = Column(Text)
    category = Column(String)
    rationale = Column(Text)
    reference_asset_ids = Column(Text)  # comma-separated BrandAsset ids

    status = Column(String, default="proposed", index=True)  # proposed | approved | rejected
    vote_note = Column(Text)

    plan = relationship("ContentPlan", back_populates="ideas")
    post_id = Column(Integer, ForeignKey("posts.id"), nullable=True)  # set after generate


def _migrate_columns() -> None:
    """Add columns introduced after first deploy (SQLite has no ALTER IF NOT EXISTS)."""
    import sqlalchemy as sa
    with engine.connect() as conn:
        rows = conn.execute(sa.text("PRAGMA table_info(posts)")).fetchall()
        existing = {r[1] for r in rows}
        for col, ddl in (
            ("video_path", "ALTER TABLE posts ADD COLUMN video_path VARCHAR"),
            ("outstand_post_id", "ALTER TABLE posts ADD COLUMN outstand_post_id VARCHAR"),
        ):
            if col not in existing:
                conn.execute(sa.text(ddl))
        conn.commit()


def _migrate_post_platforms() -> None:
    """Backfill PostPlatform rows from legacy per-platform columns."""
    import sqlalchemy as sa
    PLATFORM_MAP = {
        "x": ("x_text", "posted_x", "post_url_x"),
        "instagram": ("instagram_caption", "posted_instagram", "post_url_instagram"),
        "linkedin": ("linkedin_text", "posted_linkedin", "post_url_linkedin"),
        "tiktok": ("tiktok_caption", "posted_tiktok", "post_url_tiktok"),
    }
    with Session() as s:
        posts = s.query(Post).all()
        for post in posts:
            existing = {r.platform for r in post.platform_records}
            for platform, (text_col, posted_col, url_col) in PLATFORM_MAP.items():
                if platform in existing:
                    continue
                text = getattr(post, text_col, None)
                posted = getattr(post, posted_col, False)
                url = getattr(post, url_col, None)
                if text or posted or url:
                    pr = PostPlatform(
                        post_id=post.id,
                        platform=platform,
                        text=text,
                        posted=posted,
                        post_url=url,
                    )
                    s.add(pr)
        s.commit()


def init_db() -> None:
    """Create tables if they don't exist."""
    Base.metadata.create_all(engine)
    _migrate_columns()
    _migrate_post_platforms()


if __name__ == "__main__":
    init_db()
    print(f"DB initialised at {DB_PATH}")
