"""Lead pipeline — the research -> qualify -> draft graph.

Runs the full outbound preparation cycle and ends at the human review
gate: nothing is sent by this graph. The dashboard's Email review queue
picks up from there.
"""
from __future__ import annotations

import logging

from langgraph.graph import END, START, StateGraph

from core import research, qualify, outreach
from orchestration.state import GTMState, fail, log_step
log = logging.getLogger(__name__)


def discover_node(state: GTMState) -> dict:
    target = state.get("target", 30)
    try:
        candidates = research.discover_companies(target + 10)
    except Exception as e:  # noqa: BLE001 — missing key / rate limit is an error result
        return {"action": "error", **fail(state, f"Discovery failed: {e}")}
    return {
        "discovered": candidates,
        **log_step(state, f"Discovered {len(candidates)} candidate companies"),
    }


def research_node(state: GTMState) -> dict:
    created: list[int] = []
    for cand in state.get("discovered", []):
        if len(created) >= state.get("target", 30):
            break
        try:
            lead = research.research_company(cand)
        except Exception as e:  # noqa: BLE001 — one bad site shouldn't kill the run
            log.warning(f"Research failed for {cand.get('website')}: {e}")
            continue
        if lead:
            created.append(lead.id)
    if not created:
        return {
            "action": "done",
            **fail(state, "No companies could be researched (scrape/extraction failures?)"),
        }
    return {
        "researched_ids": created,
        **log_step(state, f"Researched {len(created)} companies with sourced facts"),
    }


def qualify_node(state: GTMState) -> dict:
    qualified = []
    for lead_id in state.get("researched_ids", []):
        lead = qualify.qualify_lead(lead_id)
        if lead and lead.status == "qualified":
            qualified.append({"id": lead.id, "score": lead.fit_score, "name": lead.name})
    qualified.sort(key=lambda x: x["score"] or 0, reverse=True)
    return {
        "qualified": qualified,
        **log_step(state, f"Qualified {len(qualified)}/{len(state.get('researched_ids', []))} leads"),
    }


def draft_node(state: GTMState) -> dict:
    drafted = []
    for q in state.get("qualified", []):
        draft = outreach.draft_first_email(q["id"])
        if draft:
            drafted.append({"lead_id": q["id"], "draft_id": draft.id, "name": q["name"]})
    return {
        "drafted": drafted,
        "action": "done",
        **log_step(state, f"Drafted {len(drafted)} first emails — waiting for human review"),
    }


def _stop_on_error(state: GTMState) -> str:
    return "end" if state.get("action") == "error" else "continue"


def build_lead_graph():
    g = StateGraph(GTMState)
    g.add_node("discover", discover_node)
    g.add_node("research", research_node)
    g.add_node("qualify", qualify_node)
    g.add_node("draft", draft_node)

    g.add_edge(START, "discover")
    g.add_conditional_edges(
        "discover", _stop_on_error,
        {"end": END, "continue": "research"})
    g.add_conditional_edges(
        "research", _stop_on_error,
        {"end": END, "continue": "qualify"})
    g.add_edge("qualify", "draft")
    g.add_edge("draft", END)
    return g


def run_lead_pipeline(target: int = 30) -> GTMState:
    """Sync entry point used by the CLI and the API."""
    graph = build_lead_graph().compile()
    return graph.invoke({"goal": "find and prepare leads", "target": target})
