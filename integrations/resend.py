"""Resend client — sends approved emails via the Resend REST API.

Inbound replies arrive through Resend's email.received webhook and are
handled by api/webhooks.py, not here.
"""
from __future__ import annotations

import logging

import requests

from core.config import settings

log = logging.getLogger(__name__)

API_BASE = "https://api.resend.com"


class ResendError(RuntimeError):
    pass


def is_configured() -> bool:
    return bool(settings.resend_api_key and settings.resend_from)


def send_email(to: str, subject: str, html: str, reply_to_message_id: str | None = None) -> str:
    """Send one email. Returns the Resend message id."""
    if not is_configured():
        raise ResendError("RESEND_API_KEY / RESEND_FROM missing — add them to .env")

    payload: dict = {
        "from": settings.resend_from,
        "to": [to],
        "subject": subject,
        "html": html,
    }
    if reply_to_message_id:
        # threading: keeps the reply in the prospect's mail client thread
        payload["headers"] = {"In-Reply-To": reply_to_message_id}

    resp = requests.post(
        f"{API_BASE}/emails",
        headers={
            "Authorization": f"Bearer {settings.resend_api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=30,
    )
    if resp.status_code not in (200, 201):
        raise ResendError(f"Resend {resp.status_code}: {resp.text[:300]}")
    return resp.json()["id"]


def to_html(text: str) -> str:
    """Very small markdown-ish plain text → html conversion for emails."""
    import html as html_mod
    escaped = html_mod.escape(text)
    paragraphs = [p.strip() for p in escaped.split("\n\n") if p.strip()]
    paras = [f"<p>{p.replace(chr(10), '<br>')}</p>" for p in paragraphs]
    return (
        '<div style="font-family:Arial,Helvetica,sans-serif;font-size:14px;'
        'line-height:1.6;color:#1a1a1a;max-width:560px">' + "".join(paras) + "</div>"
    )
