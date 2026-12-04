"""Reply pipeline — the inbound-email graph.

Every prospect reply runs through this graph:
  gate (rule engine first: stop -> blocklist forever)
  -> resolve the lead
  -> open/record on the thread
  -> classify (with the exact slots we last offered, for confirm-matching)
  -> route: block | handoff | offer slots | book | answer

The capability code (classification prompts, reply generation, booking)
stays in agents/reply_agent.py; this graph only routes and logs.
"""
from __future__ import annotations

import logging

from langgraph.graph import END, START, StateGraph

from agents import reply_agent as ra
from core import db, rules
from core.config import settings
from orchestration.state import GTMState, log_step

log = logging.getLogger(__name__)


# ── nodes ────────────────────────────────────────────────────────────

def gate_node(state: GTMState) -> dict:
    """Rule engine first — rule 3 has absolute priority, checked before any LLM call."""
    inbound = state["inbound"]
    text = inbound["subject"] + "\n" + inbound["body"]

    if rules.said_stop(text):
        lead = ra._find_lead_by_address(inbound["from_addr"])
        if lead:
            rules.block(inbound["from_addr"], reason="asked to stop")
            with db.Session() as s:
                t = s.query(db.Thread).filter_by(lead_id=lead.id).first()
                if t:
                    t.status = "stopped"
                    t.needs_human = False
                    s.add(db.EmailMessage(
                        thread_id=t.id, direction="in",
                        from_addr=inbound["from_addr"], to_addr=settings.resend_from,
                        subject=inbound["subject"], body=inbound["body"],
                        sent_by="prospect", status="sent",
                        classification="not_interested", confidence="1.0",
                    ))
                    s.commit()
                    db.log_agent_event("blocklist", lead_id=lead.id, thread_id=t.id,
                                       summary=f"{inbound['from_addr']} said stop — blocked permanently")
                    return {
                        "action": "blocked", "thread_id": t.id, "lead_id": lead.id,
                        **log_step(state, "Said stop — blocklisted, thread closed, no reply"),
                    }
        rules.block(inbound["from_addr"], reason="asked to stop")
        return {"action": "blocked",
                **log_step(state, "Unknown sender said stop — blocklisted")}

    if rules.is_blocked(inbound["from_addr"]):
        return {"action": "ignored_blocked",
                **log_step(state, "Sender is blocklisted — ignored")}

    return log_step(state, "Rule gate passed")


def resolve_lead_node(state: GTMState) -> dict:
    lead = ra._find_lead_by_address(state["inbound"]["from_addr"])
    if not lead:
        db.log_agent_event("handoff", summary=f"Unknown sender {state['inbound']['from_addr']}")
        return {"action": "unknown_sender",
                **log_step(state, "Unknown sender — flagged to human")}
    return {"lead_id": lead.id, **log_step(state, f"Resolved to lead {lead.id} ({lead.name})")}


def open_thread_node(state: GTMState) -> dict:
    if not state.get("lead_id"):
        return {"action": "unknown_sender"}
    inbound = state["inbound"]
    with db.Session() as s:
        lead = s.get(db.Lead, state["lead_id"])
        thread = ra._get_or_create_thread(lead, inbound["subject"], inbound.get("external_id", ""))
        thread_id = thread.id
    ra._record_inbound(thread, inbound["from_addr"], inbound["subject"], inbound["body"])

    # human takeover: agent stands down immediately
    with db.Session() as s:
        t = s.get(db.Thread, thread_id)
        takeover = t.human_takeover
    if takeover:
        db.log_agent_event("handoff", lead_id=state["lead_id"], thread_id=thread_id,
                           summary="Inbound received while human in control — agent stood down")
        return {"action": "human_has_takeover", "thread_id": thread_id,
                **log_step(state, "Human has takeover — agent stood down")}
    return {"thread_id": thread_id, **log_step(state, f"Inbound recorded on thread {thread_id}")}


def classify_node(state: GTMState) -> dict:
    inbound = state["inbound"]
    try:
        classification = ra.classify(
            inbound["subject"] + "\n" + inbound["body"],
            offered_slots=ra._last_offered_slots(state["thread_id"]),
        )
    except Exception as e:  # noqa: BLE001 — LLM unavailable → human handles it
        log.warning(f"Classification failed: {e}")
        classification = {"category": "other", "confidence": 0.0, "unsure": True,
                          "reason": f"classification failed: {e}"}
    category = classification.get("category", "other")
    confidence = float(classification.get("confidence", 0.5))

    # stamp the classification on the inbound message for the dashboard
    with db.Session() as s:
        msg = (
            s.query(db.EmailMessage)
            .filter(db.EmailMessage.thread_id == state["thread_id"],
                    db.EmailMessage.direction == "in")
            .order_by(db.EmailMessage.created_at.desc()).first()
        )
        if msg:
            msg.classification = category
            msg.confidence = str(confidence)
            s.commit()

    db.log_agent_event("classify", lead_id=state["lead_id"], thread_id=state["thread_id"],
                       summary=f"{category} (confidence {confidence:.2f})",
                       detail=classification)
    return {"classification": classification,
            **log_step(state, f"Classified: {category} ({confidence:.2f})")}


# ── action nodes (one per route) ─────────────────────────────────────

def block_lead_node(state: GTMState) -> dict:
    """Classifier said not_interested — same as asked-to-stop: block forever."""
    inbound = state["inbound"]
    rules.block(inbound["from_addr"], reason="classified not interested",
                thread_id=state["thread_id"])
    with db.Session() as s:
        t = s.get(db.Thread, state["thread_id"])
        t.status = "stopped"
        s.commit()
    return {"action": "blocked",
            **log_step(state, "Classified not interested — blocklisted")}


def handoff_node(state: GTMState) -> dict:
    with db.Session() as s:
        thread = s.get(db.Thread, state["thread_id"])
        lead = s.get(db.Lead, state["lead_id"])
    classification = state.get("classification", {})
    reason = (
        f"Low confidence reply ({classification.get('category')}, "
        f"{classification.get('confidence')})"
        + (f" — {classification.get('reason')}" if classification.get("reason") else "")
    )
    ra._hand_off(thread, lead, reason)
    return {"action": "needs_human", **log_step(state, f"Handed off: {reason}")}


def offer_slots_node(state: GTMState) -> dict:
    try:
        with db.Session() as s:
            thread = s.get(db.Thread, state["thread_id"])
            lead = s.get(db.Lead, state["lead_id"])
        result = ra._handle_booking_intent(
            thread, lead, float(state.get("classification", {}).get("confidence", 0.5)))
    except Exception as e:  # noqa: BLE001
        return _error_handoff(state, f"slot offer failed: {e}")
    return {"action": result.get("action", "needs_human"), "detail": result,
            **log_step(state, f"Booking intent → {result.get('action')}")}


def book_call_node(state: GTMState) -> dict:
    try:
        with db.Session() as s:
            thread = s.get(db.Thread, state["thread_id"])
            lead = s.get(db.Lead, state["lead_id"])
        result = ra._handle_booking_confirm(
            thread, lead, state["classification"],
            float(state.get("classification", {}).get("confidence", 0.5)))
    except Exception as e:  # noqa: BLE001
        return _error_handoff(state, f"booking failed: {e}")
    return {"action": result.get("action", "needs_human"), "detail": result,
            **log_step(state, f"Booking confirm → {result.get('action')}")}


def answer_node(state: GTMState) -> dict:
    try:
        with db.Session() as s:
            thread = s.get(db.Thread, state["thread_id"])
            lead = s.get(db.Lead, state["lead_id"])
        category = state["classification"].get("category", "other")
        result = ra._answer(thread, lead, category, state["inbound"]["body"],
                            float(state.get("classification", {}).get("confidence", 0.5)))
    except Exception as e:  # noqa: BLE001
        return _error_handoff(state, f"reply generation failed: {e}")
    return {"action": result.get("action", "needs_human"), "detail": result,
            **log_step(state, f"{category} → {result.get('action')}")}


def _error_handoff(state: GTMState, error: str) -> dict:
    """A capability failed mid-thread: flag for a human rather than crash."""
    try:
        with db.Session() as s:
            thread = s.get(db.Thread, state["thread_id"])
            lead = s.get(db.Lead, state["lead_id"])
            ra._hand_off(thread, lead, f"Agent error — {error}")
    except Exception:  # noqa: BLE001
        log.exception("error handoff also failed")
    return {"action": "needs_human", "detail": {"reason": error},
            **log_step(state, f"Capability error → handoff ({error})")}


# ── routing ──────────────────────────────────────────────────────────

def _decided(state: GTMState) -> bool:
    return bool(state.get("action"))


def route_after_gate(state: GTMState) -> str:
    return "end" if _decided(state) else "resolve_lead"


def route_after_thread(state: GTMState) -> str:
    return "end" if _decided(state) else "classify"


def route_after_resolve(state: GTMState) -> str:
    return "end" if _decided(state) else "open_thread"


def route_after_classify(state: GTMState) -> str:
    c = state.get("classification", {})
    category = c.get("category", "other")
    confidence = float(c.get("confidence", 0.5))
    unsure = bool(c.get("unsure", True))

    if category == "not_interested":
        return "block_lead"
    if unsure or not rules.confidence_ok(confidence):
        return "handoff"
    if category == "booking_confirm":
        return "book_call"
    if category == "booking_intent":
        return "offer_slots"
    return "answer"


def build_reply_graph():
    g = StateGraph(GTMState)
    g.add_node("gate", gate_node)
    g.add_node("resolve_lead", resolve_lead_node)
    g.add_node("open_thread", open_thread_node)
    g.add_node("classify", classify_node)
    g.add_node("block_lead", block_lead_node)
    g.add_node("handoff", handoff_node)
    g.add_node("offer_slots", offer_slots_node)
    g.add_node("book_call", book_call_node)
    g.add_node("answer", answer_node)

    g.add_edge(START, "gate")
    g.add_conditional_edges("gate", route_after_gate,
                            {"end": END, "resolve_lead": "resolve_lead"})
    g.add_conditional_edges("resolve_lead", route_after_resolve,
                            {"end": END, "open_thread": "open_thread"})
    g.add_conditional_edges("open_thread", route_after_thread,
                            {"end": END, "classify": "classify"})
    g.add_conditional_edges(
        "classify", route_after_classify,
        {"block_lead": "block_lead", "handoff": "handoff",
         "book_call": "book_call", "offer_slots": "offer_slots", "answer": "answer"})
    for node in ("block_lead", "handoff", "offer_slots", "book_call", "answer"):
        g.add_edge(node, END)
    return g


def run_reply_pipeline(from_addr: str, subject: str, body: str,
                       external_id: str | None = None) -> dict:
    """Sync entry point — same return shape as the old handle_inbound_email."""
    graph = build_reply_graph().compile()
    state: GTMState = graph.invoke({
        "goal": "handle inbound reply",
        "inbound": {"from_addr": from_addr, "subject": subject,
                    "body": body, "external_id": external_id or ""},
    })
    result = {"action": state.get("action", "error"),
              "events": state.get("events", [])}
    if state.get("thread_id"):
        result["thread_id"] = state["thread_id"]
    if state.get("lead_id"):
        result["lead_id"] = state["lead_id"]
    if state.get("detail"):
        result.update(state["detail"])
    return result
