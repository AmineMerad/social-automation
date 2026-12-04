"""Shared graph state for the GTM pipelines.

Everything nodes need travels in this dict: no ORM objects, no module
globals — state in, state out, so every step is traceable.
"""
from __future__ import annotations

from typing import Any, TypedDict


class GTMState(TypedDict, total=False):
    # routing
    goal: str
    run_id: int | None              # ties the graph to its discovery_runs ledger row

    # lead pipeline
    target: int
    discovered: list[dict]          # [{name, website, evidence_url, ...}]
    researched_ids: list[int]
    qualified: list[dict]           # [{id, score, status}]
    drafted: list[dict]             # [{lead_id, draft_id}]

    # reply pipeline
    inbound: dict                   # {from_addr, subject, body, external_id}
    lead_id: int
    thread_id: int
    classification: dict

    # content pipeline
    plan_id: int

    # outcome of the run
    action: str                     # blocked | ignored_blocked | unknown_sender |
                                    # replied | reply_drafted | booked | needs_human |
                                    # human_has_takeover | done
    detail: dict
    events: list[str]               # human-readable step log
    errors: list[str]


def log_step(state: GTMState, message: str) -> dict:
    """Append to the events log and return the state update."""
    return {"events": list(state.get("events", [])) + [message]}


def fail(state: GTMState, message: str) -> dict:
    return {"errors": list(state.get("errors", [])) + [message]}
