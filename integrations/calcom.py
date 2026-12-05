"""Cal.com API v2 client — real available slots and real bookings.

Free tier of the open-source Cal.com. Ledgerwise connects their calendar once;
the agent then offers real slots and books real calls.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from core.config import settings

log = logging.getLogger(__name__)


class CalcomError(RuntimeError):
    pass


def is_configured() -> bool:
    return bool(settings.calcom_api_key and settings.calcom_event_type_id)


def _headers(version: str) -> dict:
    if not settings.calcom_api_key:
        raise CalcomError("CALCOM_API_KEY missing — add it to .env")
    return {
        "Authorization": f"Bearer {settings.calcom_api_key}",
        # cal.com pins a version per endpoint family; the wrong value 404s
        "cal-api-version": version,
        "Content-Type": "application/json",
    }


def _get(path: str, params: dict | None = None, version: str = "2024-08-13") -> Any:
    resp = requests.get(
        f"{settings.calcom_base_url}{path}",
        headers=_headers(version), params=params or {}, timeout=30,
    )
    if resp.status_code == 401:
        raise CalcomError(
            "Cal.com rejected the API key (401 Invalid Access Token) — v2 keys are "
            "generated at cal.com → Settings → Developer → API Keys and start with "
            "'cal_live_'"
        )
    if resp.status_code != 200:
        raise CalcomError(f"Cal.com GET {path} {resp.status_code}: {resp.text[:300]}")
    body = resp.json()
    return body.get("data", body)


EVENT_TYPES_VERSION = "2024-06-14"
SLOTS_VERSION = "2024-09-04"


def list_event_types() -> list[dict]:
    """All event types on the connected Cal.com account."""
    data = _get("/event-types", version=EVENT_TYPES_VERSION)
    if isinstance(data, list):
        return data
    return data.get("event-types", data.get("eventType", [])) or []


def get_event_type() -> dict:
    """The event type Ledgerwise defined for prospect calls (e.g. 'Intro call, 30m')."""
    for ev in list_event_types():
        if ev.get("id") == settings.calcom_event_type_id:
            return ev
    raise CalcomError(f"Event type {settings.calcom_event_type_id} not found")


def available_slots(days_ahead: int = 7, max_slots: int = 6) -> list[dict]:
    """Real open slots for the next N days, ISO strings, in lead-friendly form.

    Returns [{start: iso8601, end: iso8601}] limited to business hours the
    Cal.com user already configured on their availability.
    """
    if not is_configured():
        raise CalcomError("Cal.com not configured (CALCOM_API_KEY / CALCOM_EVENT_TYPE_ID)")

    now = datetime.now(timezone.utc)
    slots: list[dict] = []
    start = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    end = (now + timedelta(days=days_ahead)).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = _get("/slots/available", params={
        "eventTypeId": settings.calcom_event_type_id,
        "startTime": start,
        "endTime": end,
    }, version=SLOTS_VERSION)
    # response: {slots: {"2026-12-10": [{"time": "..."}]}}
    slots_by_day = data.get("slots", {}) if isinstance(data, dict) else {}
    for day, day_slots in slots_by_day.items():
        if isinstance(day_slots, list):
            for s in day_slots:
                ts = s.get("time") or s.get("start")
                if not ts:
                    continue
            start_dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            slots.append({
                "start": start_dt.isoformat(),
                "end": (start_dt + timedelta(minutes=30)).isoformat(),
            })
    slots.sort(key=lambda x: x["start"])
    return slots[:max_slots]


def book(start_iso: str, name: str, email: str, lead_name: str) -> dict:
    """Book one slot. Returns the Cal.com booking payload."""
    payload = {
        "start": start_iso,
        "eventTypeId": settings.calcom_event_type_id,
        "attendee": {
            "name": name,
            "email": email,
            "timeZone": settings.calcom_timezone,
            "language": "en",
        },
        "metadata": {"lead": lead_name, "bookedBy": "ledgerwise-ai-agent"},
    }
    resp = requests.post(
        f"{settings.calcom_base_url}/bookings",
        headers=_headers("2024-08-13"), json=payload, timeout=30,
    )
    if resp.status_code not in (200, 201):
        raise CalcomError(f"Cal.com booking {resp.status_code}: {resp.text[:300]}")
    body = resp.json()
    return body.get("data", body)


def cancel_booking(booking_id: int) -> None:
    resp = requests.delete(
        f"{settings.calcom_base_url}/bookings/{booking_id}",
        headers=_headers("2024-08-13"), timeout=30,
    )
    if resp.status_code not in (200, 204):
        raise CalcomError(f"Cal.com cancel {resp.status_code}: {resp.text[:300]}")
