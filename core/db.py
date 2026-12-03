"""SQLite models — tracks every post, every comment, every reply.
Run `python -m core.db` to initialise once."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, DateTime, Boolean, ForeignKey
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from core.config import settings

log = logging.getLogger(__name__)

DB_PATH = settings.data_dir / "social.db"
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False, future=True)
Session = sessionmaker(bind=engine, future=True, expire_on_commit=False)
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


class BlocklistEntry(Base):
    """Companies/contacts that told us to stop. Checked on every send."""
    __tablename__ = "blocklist"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))
    pattern = Column(String, unique=True, index=True)  # email or domain, lowercase
    reason = Column(Text)
    source_thread_id = Column(Integer, nullable=True)


class Lead(Base):
    """A researched company. Facts carry their own source url + quote."""
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=datetime.now(timezone.utc))

    name = Column(String, index=True)
    domain = Column(String, index=True)
    website_url = Column(String)
    contact_name = Column(String)      # founder / COO / finance lead
    contact_title = Column(String)
    contact_email = Column(String, nullable=True)
    contact_email_status = Column(String, default="unknown")  # unknown|found|not_found

    # Raw research: list of {fact, source_url, source_title, quote, collected_at}
    facts_json = Column(Text, default="[]")
    # ICP signals: list of {signal, category, source_url, quote}
    # categories: hiring_finance | raised_money | new_channels | other
    signals_json = Column(Text, default="[]")

    fit_score = Column(Integer, nullable=True)          # 0-100
    fit_reasons_json = Column(Text, default="[]")       # [{reason, weight, source_url, quote}]
    score_rationale = Column(Text, default="")

    status = Column(String, default="new", index=True)
    # new → researching → qualified | disqualified → drafting
    # → awaiting_approval → approved → sent → in_conversation → booked
    # → needs_human → closed / unsubscribed
    disqualification_note = Column(Text)

    source_of_truth = Column(String)  # how we found them (query / directory)


class EmailDraft(Base):
    """AI-drafted first email awaiting human approval."""
    __tablename__ = "email_drafts"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    lead_id = Column(Integer, ForeignKey("leads.id"), index=True, nullable=False)
    subject = Column(Text)
    body = Column(Text)
    # [{claim, fact_index, source_url}] — every factual claim traced to research
    grounding_json = Column(Text, default="[]")

    version = Column(Integer, default=1)
    status = Column(String, default="draft", index=True)
    # draft → approved → sent | rejected | edited(approved with human edits)
    approved_by = Column(String)
    approved_at = Column(DateTime, nullable=True)
    edited_body = Column(Text, nullable=True)
    human_note = Column(Text)
    sent_at = Column(DateTime, nullable=True)
    resend_email_id = Column(String)

    rule_check_json = Column(Text, default="{}")  # result of compliance checks

    lead = relationship("Lead")


class Thread(Base):
    """One email conversation with one lead."""
    __tablename__ = "threads"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=datetime.now(timezone.utc))

    lead_id = Column(Integer, ForeignKey("leads.id"), index=True, nullable=False)
    subject = Column(String)
    external_id = Column(String, index=True)  # resend email id of the first send
    human_takeover = Column(Boolean, default=False, index=True)
    needs_human = Column(Boolean, default=False, index=True)
    handoff_reason = Column(Text)
    status = Column(String, default="open", index=True)  # open|closed|booked|stopped

    lead = relationship("Lead")
    messages = relationship("EmailMessage", back_populates="thread",
                            cascade="all, delete-orphan",
                            order_by="EmailMessage.created_at")


class EmailMessage(Base):
    """A single message in a thread (ours or theirs)."""
    __tablename__ = "email_messages"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    thread_id = Column(Integer, ForeignKey("threads.id"), index=True, nullable=False)
    direction = Column(String)   # out | in
    from_addr = Column(String)
    to_addr = Column(String)
    subject = Column(Text)
    body = Column(Text)

    sent_by = Column(String, default="agent")  # agent | human | prospect
    status = Column(String, default="sent")    # sent | drafted (awaiting human) | superseded
    # Agent metadata
    classification = Column(String)   # interested|question|objection|not_interested|bot_question|booking_intent|other
    confidence = Column(String)       # 0.0-1.0 as string
    auto_sent = Column(Boolean, default=False)
    handoff_reason = Column(Text)
    # [{iso, readable}] — the Cal.com slots this message offered (for confirm matching)
    offered_slots_json = Column(Text, default="[]")

    thread = relationship("Thread", back_populates="messages")


class BookedCall(Base):
    """A call the agent booked via Cal.com."""
    __tablename__ = "booked_calls"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    thread_id = Column(Integer, ForeignKey("threads.id"), index=True, nullable=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), index=True, nullable=False)
    calcom_booking_id = Column(String, index=True)
    calcom_booking_uid = Column(String, index=True)
    start_time = Column(DateTime, index=True)
    end_time = Column(DateTime, nullable=True)
    timezone = Column(String)
    attendee_email = Column(String)
    status = Column(String, default="booked")  # booked|cancelled|completed
    title = Column(String)

    lead = relationship("Lead")


class AgentEvent(Base):
    """Audit log: every agent decision, for review and debugging."""
    __tablename__ = "agent_events"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc), index=True)
    event_type = Column(String, index=True)  # research|qualify|draft|reply|classify|blocklist|booking|handoff
    lead_id = Column(Integer, nullable=True)
    thread_id = Column(Integer, nullable=True)
    summary = Column(Text)
    detail_json = Column(Text, default="{}")


def log_agent_event(event_type: str, lead_id: int | None = None,
                    thread_id: int | None = None, summary: str = "",
                    detail: dict | None = None) -> None:
    """Fire-and-forget audit entry. Never raises into the caller's flow."""
    try:
        with Session() as s:
            s.add(AgentEvent(
                event_type=event_type, lead_id=lead_id, thread_id=thread_id,
                summary=summary, detail_json=json.dumps(detail or {}, default=str),
            ))
            s.commit()
    except Exception:  # noqa: BLE001 — audit must not break the pipeline
        log.exception("log_agent_event failed")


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

        rows = conn.execute(sa.text("PRAGMA table_info(email_messages)")).fetchall()
        existing = {r[1] for r in rows}
        if "offered_slots_json" not in existing:
            conn.execute(sa.text("ALTER TABLE email_messages ADD COLUMN offered_slots_json TEXT DEFAULT '[]'"))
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
