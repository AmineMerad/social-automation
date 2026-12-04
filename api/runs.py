"""Runs API — the agent-run history: every pipeline run, with its snapshot."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.auth import verify_token
from core import db

router = APIRouter(prefix="/runs", tags=["runs"], dependencies=[Depends(verify_token)])


def _run_summary(r: db.DiscoveryRun, with_detail: bool = False) -> dict:
    data = {
        "id": r.id,
        "kind": r.kind,
        "status": r.status,
        "target": r.target,
        "started_at": str(r.started_at),
        "finished_at": str(r.finished_at) if r.finished_at else None,
        "leads_created": r.leads_created,
        "candidates": r.candidates_count,
        "researched": r.researched_count,
        "qualified": r.qualified_count,
        "drafted": r.drafted_count,
        "error": r.error,
    }
    if with_detail:
        data["events"] = _parse(r.events_json, "[]")
        data["summary"] = _parse(r.summary_json, "{}")
        with db.Session() as s:
            leads = (
                s.query(db.Lead).filter(db.Lead.discovery_run_id == r.id)
                .order_by(db.Lead.fit_score.desc().nullslast()).all()
            )
            data["leads"] = [{
                "id": l.id, "name": l.name, "domain": l.domain,
                "fit_score": l.fit_score, "status": l.status,
            } for l in leads]
    return data


def _parse(raw, default):
    try:
        return json.loads(raw) if raw else default
    except json.JSONDecodeError:
        return default


@router.get("")
def list_runs(limit: int = 50):
    """All agent runs, newest first, with their funnel snapshots."""
    with db.Session() as s:
        runs = (
            s.query(db.DiscoveryRun)
            .order_by(db.DiscoveryRun.started_at.desc())
            .limit(limit).all()
        )
        return {"data": [_run_summary(r) for r in runs]}


@router.get("/{run_id}")
def get_run(run_id: int):
    """One run in full: events, budget snapshot, and the leads it produced."""
    with db.Session() as s:
        run = s.get(db.DiscoveryRun, run_id)
        if not run:
            raise HTTPException(404, "run not found")
        return {"data": _run_summary(run, with_detail=True)}


class RunRefuseRequest(BaseModel):
    reason: str = ""


@router.post("/stale-clear")
def clear_stale():
    """Crash recovery — mark a stuck 'running' row as errored."""
    from core import usage
    cleared = usage.force_clear_live_run()
    return {"data": {"cleared": cleared}}
