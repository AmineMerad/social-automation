"""Drafts API — first-email review queue: approve / edit / reject / send."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.auth import verify_token
from core import db, outreach

router = APIRouter(prefix="/drafts", tags=["drafts"], dependencies=[Depends(verify_token)])


def _draft_detail(d: db.EmailDraft) -> dict:
    return {
        "id": d.id,
        "lead_id": d.lead_id,
        "lead_name": d.lead.name if d.lead else None,
        "lead_domain": d.lead.domain if d.lead else None,
        "contact_name": d.lead.contact_name if d.lead else None,
        "fit_score": d.lead.fit_score if d.lead else None,
        "subject": d.subject,
        "body": d.body,
        "grounding": _parse(d.grounding_json),
        "rule_check": _parse(d.rule_check_json),
        "status": d.status,
        "approved_by": d.approved_by,
        "human_note": d.human_note,
        "created_at": str(d.created_at),
    }


def _parse(raw):
    import json
    try:
        return json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []


@router.get("")
def list_drafts(status: str = "draft"):
    with db.Session() as s:
        q = s.query(db.EmailDraft).order_by(db.EmailDraft.created_at.desc())
        if status:
            q = q.filter(db.EmailDraft.status == status)
        return {"data": [_draft_detail(d) for d in q.all()]}


class ApproveDraftRequest(BaseModel):
    subject: str | None = None
    body: str | None = None


@router.post("/{draft_id}/approve")
def approve_draft(draft_id: int, req: ApproveDraftRequest):
    """Human approves (with optional edits). Sends immediately; refused on rule breach."""
    result = outreach.approve_draft(
        draft_id,
        edited_subject=req.subject,
        edited_body=req.body,
    )
    if not result.get("ok"):
        raise HTTPException(400, {"error": result.get("error"), "checks": result.get("checks")})
    return {"data": result}


class RejectDraftRequest(BaseModel):
    note: str = ""


@router.post("/{draft_id}/reject")
def reject_draft(draft_id: int, req: RejectDraftRequest):
    result = outreach.reject_draft(draft_id, req.note)
    if not result.get("ok"):
        raise HTTPException(400, result.get("error", "reject failed"))
    return {"data": result}
