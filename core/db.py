"""Database models — SQLite locally, Supabase Postgres in production.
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

DB_PATH = settings.data_dir / "gtm.db"          # only used by the sqlite fallback
DATABASE_URL = settings.database_url.strip()


def _engine():
    """Postgres when DATABASE_URL is set (Render/Supabase), sqlite otherwise."""
    if not DATABASE_URL:
        return create_engine(f"sqlite:///{DB_PATH}", echo=False, future=True)
    url = DATABASE_URL
    if url.startswith("postgres") and "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    kwargs: dict = {"echo": False, "future": True, "pool_pre_ping": True}
    if url.startswith("postgres"):
        # Recycle before Supabase's pooler drops idle connections (~5 min)
        kwargs["pool_recycle"] = 280
    return create_engine(url, **kwargs)


engine = _engine()
Session = sessionmaker(bind=engine, future=True, expire_on_commit=False)
Base = declarative_base()


class Post(Base):
    """A drafted social post (captions per platform). Caption-only: no media."""
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))
    scheduled_for = Column(DateTime(timezone=True), index=True)

    niche = Column(String, default="Ledgerwise")
    caption = Column(Text)              # base caption (platform variants below)
    x_text = Column(Text)
    linkedin_text = Column(Text)
    instagram_caption = Column(Text)
    tiktok_caption = Column(Text)


class ContentPlan(Base):
    """Monthly content plan — ideas are proposed, voted, then generated."""
    __tablename__ = "content_plans"

    id = Column(Integer, primary_key=True)
    year = Column(Integer, index=True)
    month = Column(Integer, index=True)
    status = Column(String, default="voting")  # voting | approved | generated
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))
    finalized_at = Column(DateTime(timezone=True), nullable=True)

    ideas = relationship("PostIdea", back_populates="plan", cascade="all, delete-orphan")


class PostIdea(Base):
    """A proposed post idea awaiting team vote before content generation."""
    __tablename__ = "post_ideas"

    id = Column(Integer, primary_key=True)
    plan_id = Column(Integer, ForeignKey("content_plans.id"), index=True)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))
    voted_at = Column(DateTime(timezone=True), nullable=True)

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
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))
    pattern = Column(String, unique=True, index=True)  # email or domain, lowercase
    reason = Column(Text)
    source_thread_id = Column(Integer, nullable=True)


class Lead(Base):
    """A researched company. Facts carry their own source url + quote."""
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))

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
    disqualification_note = Column(Text, nullable=True)

    source_of_truth = Column(String)  # how we found them (query / directory)
    discovery_run_id = Column(Integer, nullable=True, index=True)  # which run found this lead


class EmailDraft(Base):
    """AI-drafted first email awaiting human approval."""
    __tablename__ = "email_drafts"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))

    lead_id = Column(Integer, ForeignKey("leads.id"), index=True, nullable=False)
    subject = Column(Text)
    body = Column(Text)
    # [{claim, fact_index, source_url}] — every factual claim traced to research
    grounding_json = Column(Text, default="[]")

    version = Column(Integer, default=1)
    status = Column(String, default="draft", index=True)
    # draft → approved → sent | rejected | edited(approved with human edits)
    approved_by = Column(String)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    edited_body = Column(Text, nullable=True)
    human_note = Column(Text)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    resend_email_id = Column(String)

    rule_check_json = Column(Text, default="{}")  # result of compliance checks

    lead = relationship("Lead")


class Thread(Base):
    """One email conversation with one lead."""
    __tablename__ = "threads"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))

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
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))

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
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc))

    thread_id = Column(Integer, ForeignKey("threads.id"), index=True, nullable=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), index=True, nullable=False)
    calcom_booking_id = Column(String, index=True)
    calcom_booking_uid = Column(String, index=True)
    start_time = Column(DateTime(timezone=True), index=True)
    end_time = Column(DateTime(timezone=True), nullable=True)
    timezone = Column(String)
    attendee_email = Column(String)
    status = Column(String, default="booked")  # booked|cancelled|completed
    title = Column(String)

    lead = relationship("Lead")


class DiscoveryRun(Base):
    """Ledger of lead-discovery runs: rate-limit input + live-run state.

    One row per run attempt. The row is created the moment a run starts
    (status=running) and closed when it ends — that row IS the "agent is
    live" signal the dashboard shows. On finish it stores the full
    snapshot: funnel counts, event trail, budget before/after.
    """
    __tablename__ = "discovery_runs"

    id = Column(Integer, primary_key=True)
    kind = Column(String, default="discovery", index=True)
    started_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), index=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String, default="running")  # running | done | error | refused
    target = Column(Integer, default=30)
    leads_created = Column(Integer, default=0)

    # snapshot of what the run found (the run-history view)
    candidates_count = Column(Integer, default=0)
    researched_count = Column(Integer, default=0)
    qualified_count = Column(Integer, default=0)
    drafted_count = Column(Integer, default=0)
    events_json = Column(Text, default="[]")     # the pipeline's step log
    summary_json = Column(Text, default="{}")    # budget before/after, errors
    error = Column(Text, nullable=True)


class AgentEvent(Base):
    """Audit log: every agent decision, for review and debugging."""
    __tablename__ = "agent_events"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), index=True)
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
    """Add columns introduced after first deploy (SQLite has no ALTER IF NOT EXISTS).

    Postgres deployments start from a fresh Supabase database — create_all
    already builds the current schema, so these legacy migrations are
    sqlite-only.
    """
    if engine.dialect.name != "sqlite":
        return
    import sqlalchemy as sa
    with engine.connect() as conn:
        rows = conn.execute(sa.text("PRAGMA table_info(email_messages)")).fetchall()
        existing = {r[1] for r in rows}
        if "offered_slots_json" not in existing:
            conn.execute(sa.text("ALTER TABLE email_messages ADD COLUMN offered_slots_json TEXT DEFAULT '[]'"))

        rows = conn.execute(sa.text("PRAGMA table_info(discovery_runs)")).fetchall()
        existing = {r[1] for r in rows}
        for col, ddl in (
            ("candidates_count", "ALTER TABLE discovery_runs ADD COLUMN candidates_count INTEGER DEFAULT 0"),
            ("researched_count", "ALTER TABLE discovery_runs ADD COLUMN researched_count INTEGER DEFAULT 0"),
            ("qualified_count", "ALTER TABLE discovery_runs ADD COLUMN qualified_count INTEGER DEFAULT 0"),
            ("drafted_count", "ALTER TABLE discovery_runs ADD COLUMN drafted_count INTEGER DEFAULT 0"),
            ("events_json", "ALTER TABLE discovery_runs ADD COLUMN events_json TEXT DEFAULT '[]'"),
            ("summary_json", "ALTER TABLE discovery_runs ADD COLUMN summary_json TEXT DEFAULT '{}'"),
        ):
            if col not in existing:
                conn.execute(sa.text(ddl))

        rows = conn.execute(sa.text("PRAGMA table_info(leads)")).fetchall()
        existing = {r[1] for r in rows}
        if "discovery_run_id" not in existing:
            conn.execute(sa.text("ALTER TABLE leads ADD COLUMN discovery_run_id INTEGER"))
        conn.commit()


def init_db() -> None:
    """Create tables if they don't exist."""
    Base.metadata.create_all(engine)
    _migrate_columns()


def describe() -> str:
    """Where the data actually lives (for CLI startup messages)."""
    if not DATABASE_URL:
        return f"sqlite at {DB_PATH}"
    return f"postgres at {engine.url.render_as_string(hide_password=True)}"


if __name__ == "__main__":
    init_db()
    print(f"DB initialised: {describe()}")
