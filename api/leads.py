"""Leads API — list, detail (facts + reasons + sources), pipeline actions."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.auth import verify_token
from core import db, research, qualify, outreach

router = APIRouter(prefix="/leads", tags=["leads"], dependencies=[Depends(verify_token)])


def _lead_detail(lead: db.Lead) -> dict:
    return {
        "id": lead.id,
        "name": lead.name,
        "domain": lead.domain,
        "website_url": lead.website_url,
        "contact_name": lead.contact_name,
        "contact_title": lead.contact_title,
        "contact_email": lead.contact_email,
        "contact_email_status": lead.contact_email_status,
        "fit_score": lead.fit_score,
        "score_rationale": lead.score_rationale,
        "status": lead.status,
        "disqualification_note": lead.disqualification_note,
        "source_of_truth": lead.source_of_truth,
        "discovery_run_id": lead.discovery_run_id,
        "created_at": str(lead.created_at),
        "updated_at": str(lead.updated_at),
        "facts": json.loads(lead.facts_json or "[]"),
        "signals": json.loads(lead.signals_json or "[]"),
        "fit_reasons": json.loads(lead.fit_reasons_json or "[]"),
    }


@router.get("")
def list_leads(status: str | None = None, min_score: int | None = None):
    with db.Session() as s:
        q = s.query(db.Lead)
        if status:
            q = q.filter(db.Lead.status == status)
        if min_score is not None:
            q = q.filter(db.Lead.fit_score >= min_score)
        leads = q.order_by(db.Lead.fit_score.desc().nullslast(), db.Lead.created_at.desc()).all()
        return {"data": [_lead_detail(l) for l in leads]}


@router.get("/run-state")
def get_run_state():
    """Live-run indicator + daily allowance + Apify budget for the dashboard."""
    from core import usage
    state = usage.run_state()
    state["budget"] = usage._apify_budget()
    state["soft_budget_usd"] = __import__("core.config", fromlist=["settings"]).settings.discovery_soft_budget_usd
    return {"data": state}


@router.get("/{lead_id}")
def get_lead(lead_id: int):
    with db.Session() as s:
        lead = s.get(db.Lead, lead_id)
        if not lead:
            raise HTTPException(404, "lead not found")
        detail = _lead_detail(lead)
        drafts = (
            s.query(db.EmailDraft).filter(db.EmailDraft.lead_id == lead_id)
            .order_by(db.EmailDraft.created_at.desc()).all()
        )
        detail["drafts"] = [{
            "id": d.id, "subject": d.subject, "body": d.body,
            "grounding": json.loads(d.grounding_json or "[]"),
            "rule_check": json.loads(d.rule_check_json or "{}"),
            "status": d.status, "approved_by": d.approved_by,
            "human_note": d.human_note, "created_at": str(d.created_at),
        } for d in drafts]
        # The agent's decision trail for this lead (research/qualify/draft/
        # classify/booking/handoff) — the same audit story the inbox shows.
        evs = (
            s.query(db.AgentEvent)
            .filter(db.AgentEvent.lead_id == lead_id)
            .order_by(db.AgentEvent.created_at.desc())
            .limit(30)
            .all()
        )
        detail["events"] = [{
            "id": e.id, "type": e.event_type, "summary": e.summary,
            "created_at": str(e.created_at),
        } for e in evs]
        # The journey records: emails sent/replied on this lead and the call
        # the agent booked — the research → email → call chain in one place.
        t = s.query(db.Thread).filter_by(lead_id=lead_id).first()
        detail["thread"] = ({"id": t.id, "status": t.status,
                             "needs_human": t.needs_human} if t else None)
        calls = (
            s.query(db.BookedCall)
            .filter_by(lead_id=lead_id)
            .order_by(db.BookedCall.start_time.desc())
            .all()
        )
        detail["booked_calls"] = [{
            "id": c.id,
            "title": c.title,
            "start_time": str(c.start_time) if c.start_time else None,
            "attendee_email": c.attendee_email,
            "status": c.status,
            "calcom_booking_uid": c.calcom_booking_uid,
        } for c in calls]
        return detail


class LeadPatchRequest(BaseModel):
    contact_email: str | None = None
    contact_name: str | None = None
    contact_title: str | None = None


@router.patch("/{lead_id}")
def patch_lead(lead_id: int, req: LeadPatchRequest):
    with db.Session() as s:
        lead = s.get(db.Lead, lead_id)
        if not lead:
            raise HTTPException(404, "lead not found")
        if req.contact_email is not None:
            lead.contact_email = req.contact_email.strip().lower() or None
            lead.contact_email_status = "found" if req.contact_email.strip() else "not_found"
        if req.contact_name is not None:
            lead.contact_name = req.contact_name
        if req.contact_title is not None:
            lead.contact_title = req.contact_title
        s.commit()
        return {"data": {"ok": True}}


class RunDiscoveryRequest(BaseModel):
    target: int = 30


@router.post("/stale-run")
def clear_stale_run():
    """Crash recovery: mark a 'running' row with no live process as errored."""
    from core import usage
    cleared = usage.force_clear_live_run()
    return {"data": {"cleared": cleared}}


@router.post("/discover")
def run_discovery(req: RunDiscoveryRequest):
    """Starts the lead pipeline in a background thread and returns immediately.

    The server owns the run: reloads, tab closes and new tabs don't affect
    it — the discovery_runs ledger row is the single source of truth the
    dashboard reads. Rate-limited: one live run at a time, max runs/day,
    Apify soft budget.
    """
    import threading

    from core import usage
    from fastapi import HTTPException as _HE

    allowed, reason, _state = usage.check_discovery_allowed()
    if not allowed:
        raise _HE(429, reason)

    budget_before = usage._apify_budget()
    run = usage.start_run("discovery", req.target)
    run_id = run.id

    def _execute():
        from orchestration import gtm
        try:
            result = gtm.run_goal("find leads", target=req.target, run_id=run_id)
            budget_after = usage._apify_budget()
            funnel = {
                "candidates": result.get("discovered", 0),
                "researched": result.get("researched", 0),
                "qualified": result.get("qualified", 0),
                "drafted": result.get("drafted", 0),
            }
            usage.finish_run(
                run_id, "done", result.get("researched", 0), funnel=funnel,
                events=result.get("events", []),
                budget_before=budget_before, budget_after=budget_after,
            )
        except Exception as e:  # noqa: BLE001 — the ledger must never stay 'running'
            usage.finish_run(
                run_id, "error", 0, error=str(e),
                budget_before=budget_before, budget_after=usage._apify_budget(),
            )

    threading.Thread(target=_execute, name=f"discovery-run-{run_id}", daemon=True).start()
    return {"data": {"run_id": run_id, "status": "running", "target": req.target}}


@router.post("/{lead_id}/qualify")
def qualify_lead(lead_id: int):
    lead = qualify.qualify_lead(lead_id)
    if not lead:
        raise HTTPException(404, "lead not found")
    return {"data": _lead_detail(lead)}


@router.post("/{lead_id}/draft")
def draft_email(lead_id: int):
    draft = outreach.draft_first_email(lead_id)
    if not draft:
        raise HTTPException(400, "could not draft email (lead missing or empty generation)")
    return {"data": {"id": draft.id, "subject": draft.subject, "body": draft.body,
                     "rule_check": json.loads(draft.rule_check_json or "{}"),
                     "grounding": json.loads(draft.grounding_json or "[]")}}


@router.post("/qualify-all")
def qualify_all():
    with db.Session() as s:
        leads = s.query(db.Lead).filter(db.Lead.status == "researched").all()
        ids = [l.id for l in leads]
    results = []
    for lead_id in ids:
        lead = qualify.qualify_lead(lead_id)
        results.append({"id": lead_id, "status": lead.status, "score": lead.fit_score})
    return {"data": results}


@router.post("/draft-all")
def draft_all(min_score: int = 40):
    """Draft first emails for every qualified lead without a draft yet."""
    with db.Session() as s:
        qualified = s.query(db.Lead).filter(
            db.Lead.status == "qualified", db.Lead.fit_score >= min_score
        ).all()
        ids = [l.id for l in qualified]
    results = []
    for lead_id in ids:
        draft = outreach.draft_first_email(lead_id)
        results.append({"lead_id": lead_id, "draft_id": draft.id if draft else None})
    return {"data": results}
