"""Reply agent — reads prospect replies, decides, answers, books, hands off.

Flow for every inbound email:
  1. Rule engine first: "stop/unsubscribe" → blocklist, thread closed, no reply.
  2. LLM classifies: interested | question | objection | bot_question |
     booking_intent | booking_confirm | not_interested | other
     + confidence + whether it's unsure.
  3. Generate a response grounded in the Ledgerwise context (never a price,
     never an invented claim) or offer real Cal.com slots.
  4. Confidence >= threshold and no human takeover → send via Resend.
     Otherwise the reply is stored as 'drafted' and the thread flagged
     needs_human with the reason.

The agent never sends anything to someone on the blocklist, and never
denies being an AI.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import func

from core import db, rules, llm
from core.config import settings
from core.ledgerwise import WHO_WE_ARE, RULES, CONTACT
from integrations import calcom, resend

log = logging.getLogger(__name__)

CLASSIFY_PROMPT = """You triage an email reply in an outbound sales conversation
for Ledgerwise, a US bookkeeping firm for e-commerce brands.

{offered_context}

Categories:
- booking_intent: wants to talk / asks for a call / "yes let's talk" (no specific time yet)
- booking_confirm: picked one of the slot times we offered (extract it!)
- question: asks something concrete (about service, process, fit, references...)
- objection: pushes back ("we already have a bookkeeper", "no time", "we're fine")
- bot_question: asks if we're a bot / AI / human
- not_interested: says stop, unsubscribe, not interested, remove me
- other: anything else

You must be UNSURE (unsure=true) when: you can't tell what they want, the
message is ambiguous, they ask something you don't have the info to answer,
they're asking a decision only a human can make, or they seem angry or
confused. When unsure, a human should take over instead of the bot replying.
Confidence 0.0-1.0.

For booking_confirm, we previously offered these times:
{offered_list}
confirmed_start must be the exact ISO time in parentheses from that list that
the prospect accepted. If they name a time not on the list, prefer
unsure=true. If we never offered times, leave confirmed_start null.

Respond ONLY with JSON:
{{"category": "...", "confidence": <float>, "unsure": <bool>,
  "reason": "one line why", "confirmed_start": "ISO8601 or null",
  "language": "en"}}"""


REPLY_PROMPTS = {
    "booking_intent": """Write a short reply email offering real times for a 30-minute
call with Ledgerwise. Lead with the concrete slot options.

Available slots (offer 3 of these, in the order given, as readable times with
timezone {tz}):
{slots}

Rules:
{rules}
Plain, warm, brief. Sign off as 'Team at Ledgerwise'. If no slots exist,
do NOT invent times — say you'll follow up with options shortly.""",

    "booking_confirm": """Write a short confirmation email. The prospect confirmed this
call time: {confirmed_start} (display it in timezone {tz}, e.g. 'Tuesday, March 4 at 2:00 PM ET').

Confirm warmly in 2-3 sentences: the call is on, a calendar invite is on the
way, what to expect (quick chat about their books and whether Ledgerwise is
a fit). No price talk. Sign off as 'Team at Ledgerwise'.""",

    "bot_question": """The prospect asked whether they're talking to a bot. Answer
honestly: YES, they're talking to an AI assistant from Ledgerwise's sales
team, and a human teammate reviews every conversation and steps in on
request or when needed. Keep it short, friendly and unashamed. Offer to
hand them to a human or book a real call. Sign off as 'Team at Ledgerwise'.""",

    "question": """Answer the prospect's question. Only claim things you know from
the Ledgerwise context below. If you don't know an answer, say you'll find
out and follow up — do NOT invent. NEVER quote prices; say pricing is
discussed on the call.

Ledgerwise context:
{who}

Their question: {user_content}

Short (under 120 words), plain, helpful. End with a light next step (a short
call). Sign off as 'Team at Ledgerwise'.""",

    "objection": """The prospect raised an objection. Respond briefly (under 100 words):
acknowledge it, and give one honest reason to consider a call anyway — no
pressure, no invented claims, NO price. Offer a short call as an easy next
step. If the objection is a hard no, just thank them and close politely.

Objection: {user_content}

Sign off as 'Team at Ledgerwise'.""",
}


def _find_lead_by_address(addr: str) -> db.Lead | None:
    addr = (addr or "").strip().lower()
    with db.Session() as s:
        leads = s.query(db.Lead).filter(db.Lead.contact_email.isnot(None)).all()
        for lead in leads:
            if (lead.contact_email or "").strip().lower() == addr:
                return lead
        domain = addr.split("@")[-1] if "@" in addr else addr
        return s.query(db.Lead).filter(func.lower(db.Lead.domain) == domain).first()


def _get_or_create_thread(lead: db.Lead, subject: str, external_id: str) -> db.Thread:
    with db.Session() as s:
        thread = (
            s.query(db.Thread).filter(db.Thread.lead_id == lead.id,
                                      db.Thread.status != "stopped").first()
        )
        if not thread:
            thread = db.Thread(lead_id=lead.id, subject=subject or f"Ledgerwise × {lead.name}")
            s.add(thread)
            s.flush()
            if external_id:
                thread.external_id = thread.external_id or external_id
            s.commit()
        return thread


def _record_inbound(thread: db.Thread, from_addr: str, subject: str, body: str) -> db.EmailMessage:
    with db.Session() as s:
        msg = db.EmailMessage(
            thread_id=thread.id, direction="in", from_addr=from_addr,
            to_addr=settings.resend_from, subject=subject, body=body,
            sent_by="prospect", status="sent",
        )
        s.add(msg)
        s.commit()
        return msg


def handle_inbound_email(from_addr: str, subject: str, body: str,
                         external_id: str | None = None) -> dict:
    """Entry point for the Resend inbound webhook (and the simulator)."""
    # Rule 3 has absolute priority, checked before anything else.
    if rules.said_stop(subject + "\n" + body):
        lead = _find_lead_by_address(from_addr)
        if lead:
            rules.block(from_addr, reason="asked to stop", thread_id=None)
            with db.Session() as s:
                t = s.query(db.Thread).filter_by(lead_id=lead.id).first()
                if t:
                    t.status = "stopped"
                    t.needs_human = False
                    s.add(db.EmailMessage(
                        thread_id=t.id, direction="in", from_addr=from_addr,
                        to_addr=settings.resend_from, subject=subject, body=body,
                        sent_by="prospect", status="sent",
                        classification="not_interested", confidence="1.0",
                    ))
                    s.commit()
                    db.log_agent_event("blocklist", lead_id=lead.id, thread_id=t.id,
                                       summary=f"{from_addr} said stop — blocked permanently")
                    return {"action": "blocked", "thread_id": t.id}
        rules.block(from_addr, reason="asked to stop")
        return {"action": "blocked"}

    if rules.is_blocked(from_addr):
        log.info(f"Ignoring email from blocked address {from_addr}")
        return {"action": "ignored_blocked"}

    lead = _find_lead_by_address(from_addr)
    if not lead:
        db.log_agent_event("handoff", summary=f"Unknown sender {from_addr} — flagged to human")
        return {"action": "unknown_sender"}

    thread = _get_or_create_thread(lead, subject, external_id or "")
    _record_inbound(thread, from_addr, subject, body)

    # A human took this thread over — the agent stands down.
    with db.Session() as s:
        t = s.get(db.Thread, thread.id)
        if t.human_takeover:
            db.log_agent_event("handoff", lead_id=lead.id, thread_id=t.id,
                               summary="Inbound received while human in control — agent stood down")
            return {"action": "human_has_takeover", "thread_id": t.id}

    classification = classify(subject + "\n" + body,
                              offered_slots=_last_offered_slots(thread.id))
    category = classification.get("category", "other")
    confidence = float(classification.get("confidence", 0.5))
    unsure = bool(classification.get("unsure", True))

    with db.Session() as s:
        msg = (
            s.query(db.EmailMessage)
            .filter(db.EmailMessage.thread_id == thread.id, db.EmailMessage.direction == "in")
            .order_by(db.EmailMessage.created_at.desc()).first()
        )
        if msg:
            msg.classification = category
            msg.confidence = str(confidence)
            s.commit()

    db.log_agent_event("classify", lead_id=lead.id, thread_id=thread.id,
                       summary=f"{category} (confidence {confidence:.2f}, unsure={unsure})",
                       detail=classification)

    if category == "not_interested":
        rules.block(from_addr, reason="classified not interested", thread_id=thread.id)
        with db.Session() as s:
            t = s.get(db.Thread, thread.id)
            t.status = "stopped"
            s.commit()
        return {"action": "blocked", "thread_id": thread.id}

    if unsure or not rules.confidence_ok(confidence):
        return _hand_off(thread, lead,
                         f"Low confidence reply ({category}, {confidence:.2f})"
                         + (f" — {classification.get('reason')}" if classification.get("reason") else ""))

    if category == "booking_confirm":
        return _handle_booking_confirm(thread, lead, classification, confidence)
    if category == "booking_intent":
        return _handle_booking_intent(thread, lead, confidence)

    return _answer(thread, lead, category, body, confidence)


def _last_offered_slots(thread_id: int) -> str:
    """The slot lines (readable + ISO) we last offered this thread, for confirm-matching."""
    with db.Session() as s:
        last_out = (
            s.query(db.EmailMessage)
            .filter(db.EmailMessage.thread_id == thread_id, db.EmailMessage.direction == "out")
            .order_by(db.EmailMessage.created_at.desc()).first()
        )
        offered = json.loads(last_out.offered_slots_json or "[]") if last_out else []
    if not offered:
        return ""
    return "\n".join(f"- {s['readable']} ({s['iso']})" for s in offered)


def classify(text: str, offered_slots: str = "") -> dict:
    offered_context = ""
    offered_list = "(we did not offer specific times)"
    if offered_slots:
        offered_context = f"Context — the times we last offered the prospect:\n{offered_slots}\n"
        offered_list = offered_slots
    result = llm.chat_json([
        {"role": "system", "content": "You triage inbound sales emails. Respond ONLY with JSON."},
        {"role": "user", "content": (
            CLASSIFY_PROMPT.format(offered_context=offered_context, offered_list=offered_list)
            + "\n\nEmail:\n" + text[:4000]
        )},
    ])
    return result if isinstance(result, dict) else {"category": "other", "confidence": 0.0, "unsure": True}


def _hand_off(thread: db.Thread, lead: db.Lead, reason: str) -> dict:
    with db.Session() as s:
        t = s.get(db.Thread, thread.id)
        t.needs_human = True
        t.handoff_reason = reason
        s.commit()
    db.log_agent_event("handoff", lead_id=lead.id, thread_id=thread.id, summary=reason)
    return {"action": "needs_human", "thread_id": thread.id, "reason": reason}


def _slots() -> list[dict]:
    """Open slots as [{iso, readable}] (readable in the Ledgerwise timezone)."""
    try:
        slots = calcom.available_slots(max_slots=6)
    except calcom.CalcomError as e:
        log.warning(f"Cal.com slots unavailable: {e}")
        return []
    if not slots:
        return []
    try:
        from zoneinfo import ZoneInfo
        lead_tz = ZoneInfo(settings.calcom_timezone)
    except Exception:  # noqa: BLE001
        lead_tz = None
    out = []
    for s in slots:
        dt = datetime.fromisoformat(s["start"].replace("Z", "+00:00"))
        if lead_tz:
            readable = dt.astimezone(lead_tz).strftime("%A, %B %-d at %-I:%M %p")
            tzlabel = settings.calcom_timezone
        else:
            readable = dt.strftime("%A, %B %-d at %-I:%M %p")
            tzlabel = "UTC"
        out.append({"iso": dt.isoformat(), "readable": f"{readable} ({tzlabel})"})
    return out


def _generate_and_maybe_send(thread: db.Thread, lead: db.Lead,
                             category: str, user_content: str,
                             confidence: float, extra: dict) -> dict:
    prompt_template = REPLY_PROMPTS[category]
    slot_list = _slots()
    offered_lines = "\n".join(f"- {s['readable']}" for s in slot_list)
    prompt = prompt_template.format(
        slots=offered_lines or "NO SLOTS AVAILABLE",
        tz=settings.calcom_timezone,
        confirmed_start=extra.get("confirmed_start", ""),
        who=WHO_WE_ARE,
        user_content=user_content[:2000],
        rules=RULES,
    )
    reply = llm.chat([
        {"role": "system", "content": "You answer emails for a bookkeeping firm. Plain text only."},
        {"role": "user", "content": prompt},
    ], temperature=0.6, max_tokens=600).strip()

    # code-enforced final gate
    no_price = rules.check_no_price(reply)
    if not no_price:
        log.warning("Reply contained price language — refusing to auto-send")
        return _hand_off(thread, lead, "Agent draft mentioned pricing — refused by rule check")

    can_book = category == "booking_intent" and bool(slot_list)
    can_send = settings.leadgen_auto_send_replies and (
        can_book or confidence >= settings.leadgen_confidence_threshold
    )

    with db.Session() as s:
        t = s.get(db.Thread, thread.id)
        msg = db.EmailMessage(
            thread_id=t.id, direction="out",
            from_addr=settings.resend_from, to_addr=lead.contact_email or f"contact@{lead.domain}",
            subject="Re: " + (t.subject or ""), body=reply,
            sent_by="agent", classification=category,
            confidence=str(confidence), status="sent" if can_send else "drafted",
            offered_slots_json=json.dumps(slot_list) if category == "booking_intent" else "[]",
        )
        if not can_send and not slot_list and category == "booking_intent":
            t.needs_human = True
            t.handoff_reason = "Prospect wants a call but no Cal.com slots available"
        s.add(msg)
        s.commit()
        msg_id = msg.id

    if can_send:
        _send_outbound(lead, thread, reply, msg_id)
        return {"action": "replied", "category": category, "sent": True}
    return {"action": "reply_drafted", "category": category, "sent": False}


def _send_outbound(lead: db.Lead, thread: db.Thread, body: str, message_id: int) -> None:
    to_addr = lead.contact_email or f"contact@{lead.domain}"
    with db.Session() as s:
        t = s.get(db.Thread, thread.id)
        in_reply_to = t.external_id
    try:
        remote_id = resend.send_email(to_addr, "Re: " + (thread.subject or ""), resend.to_html(body),
                                      reply_to_message_id=in_reply_to)
        with db.Session() as s:
            m = s.get(db.EmailMessage, message_id)
            m.body = body
            s.commit()
        db.log_agent_event("reply", lead_id=lead.id, thread_id=thread.id,
                           summary=f"Auto-reply sent to {to_addr}")
    except resend.ResendError as e:
        log.error(f"Send failed: {e}")
        with db.Session() as s:
            m = s.get(db.EmailMessage, message_id)
            if m:
                m.status = "drafted"
                m.handoff_reason = f"send failed: {e}"
                t2 = s.get(db.Thread, thread.id)
                t2.needs_human = True
                s.commit()
        db.log_agent_event("reply", lead_id=lead.id, thread_id=thread.id,
                           summary=f"Send failed, flagged for human: {e}")


def _handle_booking_intent(thread: db.Thread, lead: db.Lead, confidence: float) -> dict:
    slots = _slots()
    if not slots:
        return _hand_off(thread, lead, "Prospect wants a call but Cal.com has no open slots")
    return _generate_and_maybe_send(thread, lead, "booking_intent", "", confidence, {})


def _handle_booking_confirm(thread: db.Thread, lead: db.Lead,
                            classification: dict, confidence: float) -> dict:
    confirmed = classification.get("confirmed_start")
    if not confirmed:
        return _hand_off(thread, lead, "Booking confirmation without a parseable time")

    # verify the time is a real slot we offered — never invent a booking
    with db.Session() as s:
        last_out = (
            s.query(db.EmailMessage)
            .filter(db.EmailMessage.thread_id == thread.id, db.EmailMessage.direction == "out")
            .order_by(db.EmailMessage.created_at.desc()).first()
        )
        offered = json.loads(last_out.offered_slots_json or "[]") if last_out else []
    slot_isos = {s["iso"] for s in offered}
    if confirmed not in slot_isos:
        return _hand_off(thread, lead,
                         f"Prospect confirmed a time ({confirmed}) that isn't an open slot we offered — needs a human to sort out")

    try:
        booking = calcom.book(
            confirmed,
            name=lead.contact_name or lead.name,
            email=lead.contact_email or f"contact@{lead.domain}",
            lead_name=lead.name,
        )
    except calcom.CalcomError as e:
        return _hand_off(thread, lead, f"Cal.com booking failed: {e}")

    start_dt = datetime.fromisoformat(confirmed.replace("Z", "+00:00"))
    with db.Session() as s:
        call = db.BookedCall(
            thread_id=thread.id, lead_id=lead.id,
            calcom_booking_id=str(booking.get("id", "")),
            calcom_booking_uid=booking.get("uid", ""),
            start_time=start_dt, timezone=settings.calcom_timezone,
            attendee_email=lead.contact_email or f"contact@{lead.domain}",
            title=booking.get("title", "Intro call with Ledgerwise"),
        )
        t = s.get(db.Thread, thread.id)
        t.status = "booked"
        lead_status = s.get(db.Lead, lead.id)
        lead_status.status = "booked"
        lead_status.updated_at = datetime.now(timezone.utc)
        s.add(call)
        s.commit()
        call_id = call.id

    db.log_agent_event("booking", lead_id=lead.id, thread_id=thread.id,
                       summary=f"Booked call {confirmed} via Cal.com (booking {booking.get('id')})")

    result = _generate_and_maybe_send(thread, lead, "booking_confirm", "", confidence,
                                      {"confirmed_start": confirmed})
    return {"action": "booked", "call_id": call_id, "reply": result}


def _answer(thread: db.Thread, lead: db.Lead, category: str, body: str, confidence: float) -> dict:
    return _generate_and_maybe_send(thread, lead, category, body, confidence, {})


def approve_agent_reply(message_id: int, edited_body: str | None = None) -> dict:
    """Human approves a drafted agent reply in the dashboard."""
    with db.Session() as s:
        msg = s.get(db.EmailMessage, message_id)
        if not msg or msg.status != "drafted":
            return {"ok": False, "error": "not a pending reply"}
        thread = s.get(db.Thread, msg.thread_id)
        lead = s.get(db.Lead, thread.lead_id)
        body = edited_body if edited_body is not None else msg.body
        if not rules.check_no_price(body):
            msg.handoff_reason = "Human-approved draft still mentions pricing"
            s.commit()
            return {"ok": False, "error": "price rule"}
        msg.body = body
        msg.status = "sent"
        thread.needs_human = False
        thread.handoff_reason = None
        s.commit()
        thread_id = thread.id
        lead_id = lead.id
        to_addr = msg.to_addr
    _send_outbound(lead, thread, body, message_id)
    db.log_agent_event("reply", lead_id=lead_id, thread_id=thread_id,
                       summary=f"Human approved agent reply {message_id}")
    return {"ok": True}
