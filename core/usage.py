"""Usage limits for the research pipeline — protect the Apify credit.

Rules, checked before any run starts:
  1. One live run at a time (the ledger row with status=running is the lock).
  2. Max discovery runs per day (settings.max_discovery_runs_per_day).
  3. Soft budget: stop before the Apify monthly credit is exhausted
     (settings.discovery_soft_budget_usd of the real limit read from Apify).

The ledger doubles as the dashboard's live-run signal: a row with
status=running IS the agent-is-working state.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from core import db
from core.config import settings


def run_state() -> dict:
    """Everything the dashboard needs: live run, daily allowance, budget."""
    now = datetime.now(timezone.utc)
    with db.Session() as s:
        live = (
            s.query(db.DiscoveryRun)
            .filter(db.DiscoveryRun.status == "running")
            .order_by(db.DiscoveryRun.started_at.desc()).first()
        )
        runs_today = (
            s.query(db.DiscoveryRun)
            .filter(
                db.DiscoveryRun.kind == "discovery",
                db.DiscoveryRun.status.in_(("done", "error")),
                db.DiscoveryRun.started_at >= now - timedelta(days=1),
            )
            .count()
        )
        last = (
            s.query(db.DiscoveryRun)
            .filter(db.DiscoveryRun.status.in_(("done", "error")))
            .order_by(db.DiscoveryRun.started_at.desc()).first()
        )

    state = {
        "live_run": None,
        "runs_today": runs_today,
        "max_runs_per_day": settings.max_discovery_runs_per_day,
        "runs_left_today": max(0, settings.max_discovery_runs_per_day - runs_today),
        "last_run": None,
        "budget": None,
    }
    if live:
        state["live_run"] = {
            "id": live.id,
            "target": live.target,
            "started_at": str(live.started_at),
        }
    if last:
        state["last_run"] = {
            "id": last.id,
            "status": last.status,
            "target": last.target,
            "leads_created": last.leads_created,
            "candidates": last.candidates_count,
            "researched": last.researched_count,
            "qualified": last.qualified_count,
            "drafted": last.drafted_count,
            "started_at": str(last.started_at),
            "finished_at": str(last.finished_at) if last.finished_at else None,
            "error": last.error,
        }
    return state


def check_discovery_allowed() -> tuple[bool, str, dict]:
    """(allowed, refusal_reason, current_state). Checks all three rules."""
    state = run_state()

    if state["live_run"]:
        return False, (
            f"A discovery run is already live (started {state['live_run']['started_at']}, "
            f"target {state['live_run']['target']}). One run at a time."
        ), state

    if state["runs_left_today"] <= 0:
        return False, (
            f"Daily discovery limit reached ({state['runs_today']}/{state['max_runs_per_day']} "
            f"runs in the last 24h). The limit protects the Apify credit — raise "
            f"MAX_DISCOVERY_RUNS_PER_DAY in .env if you really need more today."
        ), state

    budget = _apify_budget()
    state["budget"] = budget
    if budget and budget.get("remaining_usd", 99) <= settings.discovery_soft_budget_usd:
        return False, (
            f"Apify budget soft-capped: ${budget['remaining_usd']:.2f} remaining of "
            f"${budget['limit_usd']:.2f} this cycle (ends {str(budget.get('cycle_end'))[:10]}). "
            f"The platform stops at ${settings.discovery_soft_budget_usd:.2f} remaining "
            f"so you never burn the whole credit on one run."
        ), state
    return True, "", state


def _apify_budget() -> dict | None:
    """Live Apify usage; None if the token is missing (config check happens elsewhere)."""
    try:
        from integrations import apify
        if not apify.is_configured():
            return None
        return apify.get_usage()
    except Exception:  # noqa: BLE001 — budget info is advisory, never a crash
        return None


def start_run(kind: str, target: int) -> db.DiscoveryRun:
    with db.Session() as s:
        run = db.DiscoveryRun(kind=kind, target=target, status="running")
        s.add(run)
        s.commit()
        s.refresh(run)
        return run


def finish_run(run_id: int, status: str, leads_created: int = 0,
               error: str | None = None, funnel: dict | None = None,
               events: list | None = None, budget_before: dict | None = None,
               budget_after: dict | None = None) -> None:
    """Close a run and store its snapshot: funnel, events, budget deltas."""
    import json as _json
    summary = {}
    if budget_before:
        summary["budget_before"] = budget_before
    if budget_after:
        summary["budget_after"] = budget_after
    summary["funnel"] = funnel or {}
    with db.Session() as s:
        run = s.get(db.DiscoveryRun, run_id)
        if run:
            run.status = status
            run.finished_at = datetime.now(timezone.utc)
            run.leads_created = leads_created
            run.error = error
            run.candidates_count = (funnel or {}).get("candidates", 0)
            run.researched_count = (funnel or {}).get("researched", 0)
            run.qualified_count = (funnel or {}).get("qualified", 0)
            run.drafted_count = (funnel or {}).get("drafted", 0)
            run.events_json = _json.dumps(events or [], default=str)
            run.summary_json = _json.dumps(summary, default=str)
            s.commit()


def force_clear_live_run() -> bool:
    """Crash recovery: a 'running' row with no process behind it is stale.

    Called by the dashboard's stale-run banner; marks the row as errored.
    """
    with db.Session() as s:
        live = (
            s.query(db.DiscoveryRun)
            .filter(db.DiscoveryRun.status == "running")
            .order_by(db.DiscoveryRun.started_at.desc()).first()
        )
        if not live:
            return False
        age = datetime.now(timezone.utc) - live.started_at.replace(tzinfo=timezone.utc)
        live.status = "error"
        live.finished_at = datetime.now(timezone.utc)
        live.error = f"cleared as stale after {age}"
        s.commit()
        db.log_agent_event("research", summary=f"Stale live run cleared: started {live.started_at}")
        return True
