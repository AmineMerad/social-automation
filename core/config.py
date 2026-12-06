"""Centralised config loaded from .env. Touch this when you add new env vars."""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

# Push every .env key into os.environ BEFORE Settings reads them.
# pydantic-settings only fills the Settings object — external SDKs
# (LangSmith's tracer, for example) read os.environ directly, so without
# this the LANGSMITH_* keys in .env were silently inert.
load_dotenv(BASE_DIR / ".env", override=False)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # AI — text (Groq free tier, OpenRouter optional fallback)
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    openrouter_llm_model: str = "openai/gpt-4o"

    # Content cadence for Ledgerwise's own social content
    brand_name: str = "Ledgerwise"
    posts_per_month: int = 15
    post_hour: int = 9
    post_minute: int = 0

    # Research — Apify (default) with Firecrawl fallback
    # https://apify.com → Settings → API & Integrations → API token
    apify_api_token: str = ""
    research_backend: str = "apify"  # apify | firecrawl
    firecrawl_api_key: str = ""
    firecrawl_base_url: str = "https://api.firecrawl.dev/v1"
    # Outbound email (Resend)
    resend_api_key: str = ""
    # e.g. "Ledgerwise <amine@updates.ledgerwise.example>" — verified sending domain
    resend_from: str = ""
    # Webhook: replies routed to our inbound endpoint, then forwarded here
    reply_inbox_webhook_secret: str = ""

    # Booking (Cal.com API v2, free tier)
    calcom_api_key: str = ""
    calcom_base_url: str = "https://api.cal.com/v2"
    calcom_event_type_id: int = 0
    calcom_timezone: str = "America/New_York"

    # Agent behaviour
    leadgen_auto_send_replies: bool = True
    leadgen_confidence_threshold: float = 0.75
    leadgen_target_company_count: int = 40
    # Research rate limits — the Apify free credit is the real constraint;
    # these stop the platform before the money runs out, not after.
    max_discovery_runs_per_day: int = 3
    discovery_soft_budget_usd: float = 3.5  # of Apify's $5/month

    # Persistence — Supabase Postgres in production (Render's disk is
    # ephemeral); empty = local SQLite at data/gtm.db
    database_url: str = ""

    # Dashboard API — FastAPI server for frontend
    dashboard_api_key: str = ""

    # Paths
    data_dir: Path = BASE_DIR / "data"
    logs_dir: Path = BASE_DIR / "logs"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.logs_dir):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
