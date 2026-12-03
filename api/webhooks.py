"""Webhooks — Resend inbound email (email.received) and Cal.com booking events.

Resend signs webhooks; we verify the svix signature when configured.
"""
from __future__ import annotations

import base64
import hmac
import hashlib
import json
import logging

from fastapi import APIRouter, Header, HTTPException, Request

from agents import reply_agent
from core import db
from core.config import settings
from integrations import calcom

log = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _verify_resend_signature(body: bytes, signature_header: str | None) -> None:
    secret = settings.reply_inbox_webhook_secret
    if not secret:
        return  # not configured (dev) — accept, log loudly
    if not signature_header:
        raise HTTPException(401, "missing signature")
    try:
        timestamp, sig = signature_header.split(",", 1)
        sig = sig.removeprefix("v1=")
        signed = timestamp.encode() + b"." + body
        expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            raise HTTPException(401, "invalid signature")
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(401, f"signature verification failed: {e}")


@router.post("/resend")
async def resend_webhook(request: Request,
                         svix_signature: str | None = Header(None, alias="svix-signature")):
    """Resend 'email.received': a prospect replied to our outreach."""
    body = await request.body()
    _verify_resend_signature(body, svix_signature)
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        raise HTTPException(400, "bad json")

    event_type = payload.get("type")
    if event_type != "email.received":
        return {"ok": True, "ignored": event_type}

    data = payload.get("data", {})
    from_addr = _extract_from(data)
    subject = data.get("subject", "")
    body_text = _extract_body(data)
    external_id = data.get("email_id")

    if not from_addr:
        raise HTTPException(400, "no from address in webhook payload")

    result = reply_agent.handle_inbound_email(from_addr, subject, body_text, external_id)
    return {"ok": True, "result": result}


def _extract_from(data: dict) -> str:
    from_field = data.get("from") or ""
    if isinstance(from_field, dict):
        return from_field.get("email") or ""
    # "Name <email@x.com>" → email@x.com
    if "<" in from_field and ">" in from_field:
        return from_field.split("<", 1)[1].split(">", 1)[0].strip()
    return from_field.strip()


def _extract_body(data: dict) -> str:
    html = data.get("html")
    text = data.get("text")
    if text:
        return text
    if html:
        # very small html strip; good enough for reply text
        import re
        text = re.sub(r"<br\s*/?>", "\n", html, flags=re.I)
        text = re.sub(r"<[^>]+>", "", text)
        return text
    return ""


@router.post("/calcom")
async def calcom_webhook(request: Request):
    """Cal.com booking events — BOOKING_CREATED / BOOKING_RESCHEDULED / BOOKING_CANCELLED."""
    payload = await request.json()
    event_type = payload.get("type") or payload.get("event", "")
    data = payload.get("payload", payload)
    booking_uid = (data.get("uid") or data.get("bookingUid") or "")
    log.info(f"Cal.com webhook: {event_type} uid={booking_uid}")

    with db.Session() as s:
        call = s.query(db.BookedCall).filter(
            db.BookedCall.calcom_booking_uid == booking_uid).first()
        if call:
            if "CANCELLED" in str(event_type).upper():
                call.status = "cancelled"
                db.log_agent_event("booking", lead_id=call.lead_id,
                                   summary=f"Cal.com booking {booking_uid} cancelled")
            elif "RESCHEDULED" in str(event_type).upper():
                start = data.get("startTime")
                if start:
                    call.start_time = start
                    db.log_agent_event("booking", lead_id=call.lead_id,
                                       summary=f"Cal.com booking {booking_uid} rescheduled to {start}")
            s.commit()
    return {"ok": True}
