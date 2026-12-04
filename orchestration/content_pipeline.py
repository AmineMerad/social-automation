"""Content pipeline — Ledgerwise's own social content graph.

Reuses the repo's existing content engine (propose ideas -> team vote ->
generate) as a graph. It ends at the voting gate; generation after the
team approves happens through the existing plan endpoints.

For Ledgerwise this is GTM content: posts that attract e-commerce
founders who drown in their own books.
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from core import planning
from orchestration.state import GTMState, fail, log_step


def propose_node(state: GTMState) -> dict:
    try:
        plan = planning.propose_ideas(count=6)
    except Exception as e:  # noqa: BLE001 — a failed proposal run is an error, not a crash
        return {"action": "error", **fail(state, f"Content proposal failed: {e}")}
    return {
        "plan_id": plan.id,
        "action": "done",
        **log_step(state, f"Proposed 6 content ideas in plan {plan.id} — waiting for team votes"),
    }


def build_content_graph():
    g = StateGraph(GTMState)
    g.add_node("propose", propose_node)
    g.add_edge(START, "propose")
    g.add_edge("propose", END)
    return g


def run_content_pipeline() -> GTMState:
    graph = build_content_graph().compile()
    return graph.invoke({"goal": "propose this month's content"})
