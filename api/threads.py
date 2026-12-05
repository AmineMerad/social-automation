"""Threads API — conversations, human takeover, reply review, inbound simulator."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.auth import verify_token
from core import db, rules
from agents import reply_agent

router = APIRouter(prefix="/threads", tags=["threads"], dependencies=[Depends(verify_token)])


def _thread_detail(t: db.Thread) -> dict:
    lead = t.lead
    # The agent's decision trail for this conversation: every rule-gate,
    # classification, booking and handoff decision, newest first. This is the
    # audit story — why the agent did what it did — next to the messages.
    with db.Session() as s:
        evs = (
            s.query(db.AgentEvent)
            .filter((db.AgentEvent.thread_id == t.id)
                    | (db.AgentEvent.lead_id == t.lead_id))
            .order_by(db.AgentEvent.created_at.desc())
            .limit(30)
            .all()
        )
        events = [{
            "id": e.id,
            "type": e.event_type,
            "summary": e.summary,
            "created_at": str(e.created_at),
        } for e in evs]
    return {
        "id": t.id,
        "lead_id": t.lead_id,
        "lead_name": lead.name if lead else None,
        "lead_domain": lead.domain if lead else None,
        "subject": t.subject,
        "status": t.status,
        "human_takeover": t.human_takeover,
        "needs_human": t.needs_human,
        "handoff_reason": t.handoff_reason,
        "updated_at": str(t.updated_at),
        "agent_events": events,
        "messages": [{
            "id": m.id,
            "direction": m.direction,
            "from_addr": m.from_addr,
            "to_addr": m.to_addr,
            "body": m.body,
            "sent_by": m.sent_by,
            "status": m.status,
            "classification": m.classification,
            "confidence": m.confidence,
            "handoff_reason": m.handoff_reason,
            "created_at": str(m.created_at),
        } for m in t.messages],
    }


@router.get("")
def list_threads(needs_human: bool | None = None):
    with db.Session() as s:
        q = s.query(db.Thread).order_by(db.Thread.updated_at.desc())
        if needs_human is not None:
            q = q.filter(db.Thread.needs_human == needs_human)
        return {"data": [_thread_detail(t) for t in q.all()]}


@router.get("/{thread_id}")
def get_thread(thread_id: int):
    with db.Session() as s:
        t = s.get(db.Thread, thread_id)
        if not t:
            raise HTTPException(404, "thread not found")
        return {"data": _thread_detail(t)}


class TakeoverRequest(BaseModel):
    takeover: bool


@router.post("/{thread_id}/takeover")
def set_takeover(thread_id: int, req: TakeoverRequest):
    """Human takes (or releases) control of a thread. While taken, agent stands down."""
    with db.Session() as s:
        t = s.get(db.Thread, thread_id)
        if not t:
            raise HTTPException(404, "thread not found")
        t.human_takeover = req.takeover
        if req.takeover:
            t.needs_human = False
            t.handoff_reason = None
            # pending agent drafts stay pending until the human approves or discards them
        s.commit()
        db.log_agent_event("handoff", thread_id=thread_id,
                           summary="Human took over thread" if req.takeover else "Human released thread to agent")
        return {"data": {"id": t.id, "human_takeover": t.human_takeover}}


class ApproveReplyRequest(BaseModel):
    body: str | None = None  # optional human edit


@router.post("/messages/{message_id}/approve")
def approve_reply(message_id: int, req: ApproveReplyRequest):
    result = reply_agent.approve_agent_reply(message_id, req.body)
    if not result.get("ok"):
        raise HTTPException(400, result.get("error", "approval failed"))
    return {"data": result}


@router.delete("/messages/{message_id}")
def discard_reply(message_id: int):
    """Human discards a pending agent reply (don't send anything)."""
    with db.Session() as s:
        msg = s.get(db.EmailMessage, message_id)
        if not msg or msg.status != "drafted":
            raise HTTPException(400, "not a pending reply")
        msg.status = "superseded"
        s.commit()
        db.log_agent_event("reply", thread_id=msg.thread_id,
                           summary=f"Agent reply {message_id} discarded by human")
    return {"data": {"ok": True}}


class HumanMessageRequest(BaseModel):
    body: str


@router.post("/{thread_id}/messages")
def send_human_message(thread_id: int, req: HumanMessageRequest):
    """Sales team writes and sends a message themselves."""
    from integrations import resend
    from core.config import settings as st

    if not resend.is_configured():
        raise HTTPException(400, "Resend not configured — cannot send")

    with db.Session() as s:
        t = s.get(db.Thread, thread_id)
        if not t:
            raise HTTPException(404, "thread not found")
        lead = s.get(db.Lead, t.lead_id)
        to_addr = lead.contact_email or f"contact@{lead.domain}"
        if rules.is_blocked(to_addr):
            raise HTTPException(403, "this contact is on the blocklist — cannot contact again")
        subject = "Re: " + (t.subject or "")
        msg = db.EmailMessage(
            thread_id=thread_id, direction="out", from_addr=st.resend_from,
            to_addr=to_addr, subject=subject, body=req.body,
            sent_by="human", status="drafted",
        )
        s.add(msg)
        s.commit()
        msg_id = msg.id

    resend.send_email(to_addr, subject, resend.to_html(req.body))
    with db.Session() as s:
        m = s.get(db.EmailMessage, msg_id)
        m.status = "sent"
        s.commit()
    db.log_agent_event("reply", thread_id=thread_id,
                       summary="Human sent a message manually")
    return {"data": {"ok": True, "sent": True}}


class SimulateInboundRequest(BaseModel):
    from_addr: str
    subject: str = ""
    body: str


@router.post("/simulate-inbound")
def simulate_inbound(req: SimulateInboundRequest):
    """Demo/testing: run the reply agent on an inbound email without Resend webhooks."""
    result = reply_agent.handle_inbound_email(req.from_addr, req.subject, req.body)
    return {"data": result}
