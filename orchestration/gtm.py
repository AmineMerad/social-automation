"""GTM entry point — one platform, many capabilities.

Routes a goal to the right LangGraph pipeline. This is the function the
CLI and API call; the "one GTM agent" story lives here.
"""
from __future__ import annotations

from orchestration.content_pipeline import run_content_pipeline
from orchestration.lead_pipeline import run_lead_pipeline
from orchestration.reply_pipeline import run_reply_pipeline

CAPABILITIES = ["leads", "reply", "content"]


def run_goal(goal: str, target: int = 30, run_id: int | None = None) -> dict:
    """Route a natural goal to a pipeline.

    "find 10 leads"          -> lead pipeline (research -> qualify -> draft)
    "propose content"        -> content pipeline (idea proposals for voting)
    run_id ties the graph's results back to the discovery_runs ledger.
    """
    g = goal.lower()

    try:
        if any(w in g for w in ("lead", "prospect", "research", "outbound")):
            state = run_lead_pipeline(target=target, run_id=run_id)
            return _summary(state)

        if any(w in g for w in ("content", "post", "linkedin", "social")):
            state = run_content_pipeline()
            return _summary(state)
    except Exception as e:  # noqa: BLE001 — graph crashes become error results
        return {"ok": False, "action": "error", "events": [],
                "errors": [f"pipeline crashed: {e}"]}

    return {"ok": False, "error": f"Goal not routable. Capabilities: {CAPABILITIES}"}


def handle_inbound(from_addr: str, subject: str, body: str,
                   external_id: str | None = None) -> dict:
    """Inbound replies always go through the reply graph."""
    return run_reply_pipeline(from_addr, subject, body, external_id)


def _summary(state: dict) -> dict:
    return {
        "ok": not state.get("errors"),
        "action": state.get("action", "done"),
        "events": state.get("events", []),
        "errors": state.get("errors", []),
        "discovered": len(state.get("discovered", []) or []),
        "researched": len(state.get("researched_ids", []) or []),
        "qualified": len(state.get("qualified", []) or []),
        "drafted": len(state.get("drafted", []) or []),
        "plan_id": state.get("plan_id"),
    }
