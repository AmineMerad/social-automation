"""Calls API — booked calls + slot offering from Cal.com."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.auth import verify_token
from core import db
from integrations import calcom

router = APIRouter(prefix="/calls", tags=["calls"], dependencies=[Depends(verify_token)])


@router.get("/slots")
def get_slots():
    """Real open slots the agent can offer a prospect."""
    try:
        slots = calcom.available_slots(max_slots=12)
    except calcom.CalcomError as e:
        raise HTTPException(502, str(e))
    return {"data": slots, "configured": calcom.is_configured()}


@router.get("")
def list_calls():
    with db.Session() as s:
        calls = (
            s.query(db.BookedCall)
            .order_by(db.BookedCall.start_time.desc()).all()
        )
        data = []
        for c in calls:
            lead = s.get(db.Lead, c.lead_id)
            thread = s.get(db.Thread, c.thread_id) if c.thread_id else None
            data.append({
                "id": c.id,
                "lead_id": c.lead_id,
                "lead_name": lead.name if lead else None,
                "thread_id": c.thread_id,
                "start_time": str(c.start_time),
                "timezone": c.timezone,
                "attendee_email": c.attendee_email,
                "title": c.title,
                "status": c.status,
                "calcom_booking_uid": c.calcom_booking_uid,
                "calcom_url": (
                    f"https://cal.com/booking/{c.calcom_booking_uid}"
                    if c.calcom_booking_uid else None
                ),
            })
        return {"data": data}


class ManualBookRequest(BaseModel):
    """Sales team books a prospect into a slot from the dashboard."""
    thread_id: int
    start: str


@router.post("/book")
def manual_book(req: ManualBookRequest):
    with db.Session() as s:
        t = s.get(db.Thread, req.thread_id)
        if not t:
            raise HTTPException(404, "thread not found")
        lead = s.get(db.Lead, t.lead_id)
        thread_id = t.id
        lead_id = lead.id
        name = lead.contact_name or lead.name
        email = lead.contact_email or f"contact@{lead.domain}"
        lead_name = lead.name

    try:
        booking = calcom.book(req.start, name=name, email=email, lead_name=lead_name)
    except calcom.CalcomError as e:
        raise HTTPException(502, str(e))

    from datetime import datetime
    start_dt = datetime.fromisoformat(req.start.replace("Z", "+00:00"))
    with db.Session() as s:
        call = db.BookedCall(
            thread_id=thread_id, lead_id=lead_id,
            calcom_booking_id=str(booking.get("id", "")),
            calcom_booking_uid=booking.get("uid", ""),
            start_time=start_dt, timezone=calcom.settings.calcom_timezone,
            attendee_email=email, title=booking.get("title", "Intro call with Ledgerwise"),
        )
        t2 = s.get(db.Thread, thread_id)
        if t2:
            t2.status = "booked"
        l2 = s.get(db.Lead, lead_id)
        if l2:
            l2.status = "booked"
        s.add(call)
        s.commit()
        db.log_agent_event("booking", lead_id=lead_id, thread_id=thread_id,
                           summary=f"Call booked manually by sales team for {req.start}")
        return {"data": {"ok": True, "booking": booking, "call_id": call.id}}
