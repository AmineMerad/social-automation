"""Settings API — runtime-editable configuration shown in the dashboard.

Currently: email (Resend) configuration. Values are persisted to .env and
applied to the running settings object so no restart is needed.
"""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.auth import verify_token
from core.config import BASE_DIR, settings

router = APIRouter(prefix="/settings", tags=["settings"], dependencies=[Depends(verify_token)])

ENV_PATH = BASE_DIR / ".env"

# "Ledgerwise <amine@acme.com>" or plain "amine@acme.com" — both accepted
_ADDR = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
FROM_RE = re.compile(rf"^(?:[^<>]*<{_ADDR}>|{_ADDR})$")


def _env_upsert(key: str, value: str) -> None:
    """Create or replace one KEY=... line in .env, preserving everything else."""
    lines = []
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    replaced = False
    for i, line in enumerate(lines):
        if line.strip().startswith(f"{key}="):
            lines[i] = f"{key}={value}"
            replaced = True
            break
    if not replaced:
        lines.append(f"{key}={value}")
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


class EmailSettingsRequest(BaseModel):
    resend_api_key: str | None = None
    resend_from: str | None = None


class CalendarSettingsRequest(BaseModel):
    calcom_api_key: str | None = None
    calcom_event_type_id: int | None = None


@router.get("/email")
def get_email_settings():
    """Email send configuration status for the dashboard settings card."""
    from integrations import resend
    return {
        "data": {
            "resend_api_key_set": bool(settings.resend_api_key),
            "resend_from": settings.resend_from,
            "configured": resend.is_configured(),
        }
    }


@router.put("/email")
def update_email_settings(req: EmailSettingsRequest):
    """Set RESEND_API_KEY / RESEND_FROM. Persisted to .env, live without restart."""
    updates: dict[str, str] = {}

    if req.resend_api_key is not None:
        key = req.resend_api_key.strip()
        if key and not key.startswith("re_"):
            raise HTTPException(422, "Resend API keys start with 're_'")
        updates["RESEND_API_KEY"] = key

    if req.resend_from is not None:
        from_addr = req.resend_from.strip()
        if from_addr and not FROM_RE.match(from_addr):
            raise HTTPException(
                422,
                'Use "Your Name <you@yourdomain.com>" or "you@yourdomain.com" '
                "— the domain must be verified in Resend",
            )
        updates["RESEND_FROM"] = from_addr

    if not updates:
        raise HTTPException(422, "nothing to update")

    for key, value in updates.items():
        _env_upsert(key, value)
        # keep the running process consistent with the file
        setattr(settings, key.lower(), value)

    from integrations import resend
    return {
        "data": {
            "ok": True,
            "resend_api_key_set": bool(settings.resend_api_key),
            "resend_from": settings.resend_from,
            "configured": resend.is_configured(),
        }
    }


@router.get("/calendar")
def get_calendar_settings():
    """Calendar (Cal.com) configuration status for the settings card."""
    from integrations import calcom
    return {
        "data": {
            "calcom_api_key_set": bool(settings.calcom_api_key),
            "calcom_event_type_id": settings.calcom_event_type_id,
            "configured": calcom.is_configured(),
        }
    }


@router.put("/calendar")
def update_calendar_settings(req: CalendarSettingsRequest):
    """Set CALCOM_API_KEY / CALCOM_EVENT_TYPE_ID. Persisted to .env, live without restart."""
    updates: dict[str, str] = {}

    if req.calcom_api_key is not None:
        key = req.calcom_api_key.strip()
        if key and not key.startswith("cal_"):
            raise HTTPException(
                422,
                "Cal.com API v2 keys start with 'cal_live_' — generate one at "
                "cal.com → Settings → Developer → API Keys (keys starting with "
                "'al_' are from another section and are rejected by the API)",
            )
        updates["CALCOM_API_KEY"] = key

    if req.calcom_event_type_id is not None:
        updates["CALCOM_EVENT_TYPE_ID"] = str(req.calcom_event_type_id)

    if not updates:
        raise HTTPException(422, "nothing to update")

    for key, value in updates.items():
        _env_upsert(key, value)
        # keep the running process consistent with the file
        setattr(settings, key.lower(), value)
    if "CALCOM_EVENT_TYPE_ID" in updates:
        settings.calcom_event_type_id = int(updates["CALCOM_EVENT_TYPE_ID"])

    from integrations import calcom
    return {
        "data": {
            "ok": True,
            "calcom_api_key_set": bool(settings.calcom_api_key),
            "calcom_event_type_id": settings.calcom_event_type_id,
            "configured": calcom.is_configured(),
        }
    }


@router.get("/calendar/event-types")
def list_calendar_event_types():
    """Live list of the account's Cal.com event types, to pick CALCOM_EVENT_TYPE_ID."""
    from fastapi import HTTPException as _HE

    from integrations import calcom
    try:
        items = calcom.list_event_types()
    except calcom.CalcomError as e:
        raise _HE(400, str(e))
    return {"data": [
        {"id": ev.get("id"), "title": ev.get("title"), "length": ev.get("lengthInMinutes")}
        for ev in items
    ]}
