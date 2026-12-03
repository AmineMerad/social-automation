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


def _headers() -> dict:
    if not settings.calcom_api_key:
        raise CalcomError("CALCOM_API_KEY missing — add it to .env")
    return {
        "Authorization": f"Bearer {settings.calcom_api_key}",
        "cal-api-version": "2024-08-13",
        "Content-Type": "application/json",
    }


def _get(path: str, params: dict | None = None) -> Any:
    resp = requests.get(
        f"{settings.calcom_base_url}{path}",
        headers=_headers(), params=params or {}, timeout=30,
    )
    if resp.status_code != 200:
        raise CalcomError(f"Cal.com GET {path} {resp.status_code}: {resp.text[:300]}")
    body = resp.json()
    return body.get("data", body)


def get_event_type() -> dict:
    """The event type Ledgerwise defined for prospect calls (e.g. 'Intro call, 30m')."""
    data = _get("/event-types")
    items = data if isinstance(data, list) else data.get("event-types", [])
    for ev in items:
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
    # windowed request: cal.com returns up to a month per call
    start = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    end = (now + timedelta(days=days_ahead)).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = _get("/slots", params={
        "eventTypeId": settings.calcom_event_type_id,
        "start": start,
        "end": end,
    })
    slots_by_day = data.get("slots", {}) if isinstance(data, dict) else {}
    for day, day_slots in slots_by_day.items():
        for s in day_slots:
            ts = s.get("start")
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
        headers=_headers(), json=payload, timeout=30,
    )
    if resp.status_code not in (200, 201):
        raise CalcomError(f"Cal.com booking {resp.status_code}: {resp.text[:300]}")
    body = resp.json()
    return body.get("data", body)


def cancel_booking(booking_id: int) -> None:
    resp = requests.delete(
        f"{settings.calcom_base_url}/bookings/{booking_id}",
        headers=_headers(), timeout=30,
    )
    if resp.status_code not in (200, 204):
        raise CalcomError(f"Cal.com cancel {resp.status_code}: {resp.text[:300]}")
