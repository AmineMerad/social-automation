"""Centralised config loaded from .env. Touch this when you add new env vars."""
from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # AI — text
    groq_api_key: str = ""

    # AI — images & video (Higgsfield)
    higgsfield_api_key: str = ""
    higgsfield_api_secret: str = ""
    higgsfield_image_model: str = "bytedance/seedream/v4/text-to-image"
    higgsfield_video_model: str = "higgsfield-ai/dop/standard/image-to-video"
    higgsfield_image_resolution: str = "2K"
    higgsfield_video_enabled: bool = True

    # Publishing (Outstand unified API)
    publish_backend: str = "outstand"
    outstand_api_key: str = ""
    # Comma-separated networks to publish (empty = all connected accounts)
    outstand_accounts: str = "x,linkedin,instagram,tiktok"

    # Brand
    brand_name: str = "wasat"
    niche: str = (
        "automated halal investment platform — Shariah-compliant portfolios, "
        "low fees, transparent screening"
    )
    brand_voice: str = (
        "trustworthy like a private banker, sharp like a fintech founder. "
        "Confident on returns and methodology. Specific about screening "
        "(AAOIFI, sukuk, shariah-compliant equities, riba-free). Never "
        "preachy about Islam, never reduces the faith to a marketing "
        "checkbox. Numbers and transparency over hype. Skeptical of "
        "conventional finance. Treats the audience as smart professionals."
    )
    target_audience: str = (
        "Muslim professionals 25-50, value-aligned investors, often first or "
        "second-generation immigrants in the West, salary + savings, burned "
        "by high-fee advisors, tired of riba-based options. Skeptical of "
        "marketing. Will read the methodology."
    )
    brand_primary_hex: str = "00CC99"
    brand_secondary_hex: str = "6953FE"
    brand_font_headline: str = "Switzer"
    brand_font_body: str = "Plus Jakarta Sans"

    # Schedule
    posts_per_month: int = 15
    post_hour: int = 9
    post_minute: int = 0
    timezone: str = "Europe/Paris"

    # Comment reply
    auto_reply: str = "enabled"
    reply_voice: str = "friendly, helpful, brief"

    # Paths
    data_dir: Path = BASE_DIR / "data"
    assets_dir: Path = BASE_DIR / "assets"
    logs_dir: Path = BASE_DIR / "logs"
    brand_dir: Path = BASE_DIR / "brand"
    bucket_dir: Path = BASE_DIR / "brand" / "bucket"
    guidelines_path: Path = BASE_DIR / "brand" / "guidelines.md"
    brand_notes_dir: Path = BASE_DIR / "brand" / "notes"

    # Brand bucket — vision model for fast image extraction (Groq)
    vision_model: str = "llama-3.2-11b-vision-preview"

    # Cloudflare R2 — cloud storage for brand assets and generated media
    r2_account_id: str = ""
    r2_access_key: str = ""
    r2_secret_key: str = ""
    r2_bucket_name: str = "social-automation"
    r2_public_url: str = ""  # e.g. https://pub-xxxxx.r2.dev
    r2_region: str = "auto"

    # Dashboard API — FastAPI server for frontend
    dashboard_api_key: str = ""

    # Ledgerwise case — AI lead platform
    # Research (Firecrawl search + scrape; free tier)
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
    calcom_username: str = ""
    # Agent behaviour
    leadgen_auto_send_replies: bool = True
    leadgen_confidence_threshold: float = 0.75
    leadgen_target_company_count: int = 40

    # OpenRouter — vision and LLM API (alternative to Groq for vision and text)
    openrouter_api_key: str = ""
    openrouter_vision_model: str = "openai/gpt-4o"  # fallback: anthropic/claude-3.5-sonnet
    openrouter_llm_model: str = "openai/gpt-4o"  # text/idea generation: gpt-4o, claude-3.5-sonnet, etc.

    def ensure_dirs(self) -> None:
        for d in (
            self.data_dir, self.assets_dir, self.logs_dir,
            self.brand_dir, self.bucket_dir, self.brand_notes_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
