"""Leads CLI — the Ledgerwise pipeline from the terminal.

  leads discover [--target N]   search + research real companies (Firecrawl)
  leads list                    show leads with scores
  leads qualify [--all]         score researched leads
  leads draft [--all]           draft first emails for qualified leads
  reply simulate                feed a fake inbound reply through the agent
  calls slots                   show the real Cal.com slots we can offer
"""
from __future__ import annotations

import json
from datetime import datetime

import typer
from rich.console import Console
from rich.table import Table

from core import db, qualify, outreach, rules

leads_app = typer.Typer(help="Lead platform — research, qualify, draft")
console = Console()


@leads_app.command("discover")
def discover(
    target: int = typer.Option(30, help="How many companies to research"),
):
    """Run the LangGraph lead pipeline: research -> qualify -> draft."""
    from core import usage
    from orchestration import gtm
    allowed, reason, _ = usage.check_discovery_allowed()
    if not allowed:
        console.print(f"✗ {reason}", style="red")
        raise typer.Exit(1)
    budget_before = usage._apify_budget()
    run = usage.start_run("discovery", target)
    result = gtm.run_goal("find leads", target=target, run_id=run.id)
    funnel = {
        "candidates": result.get("discovered", 0),
        "researched": result.get("researched", 0),
        "qualified": result.get("qualified", 0),
        "drafted": result.get("drafted", 0),
    }
    if result["errors"]:
        usage.finish_run(run.id, "error", result.get("researched", 0),
                         "; ".join(result["errors"]), funnel=funnel,
                         events=result.get("events", []),
                         budget_before=budget_before,
                         budget_after=usage._apify_budget())
        console.print(f"✗ {result['errors']}", style="red")
        raise typer.Exit(1)
    usage.finish_run(run.id, "done", result.get("researched", 0), funnel=funnel,
                     events=result.get("events", []),
                     budget_before=budget_before,
                     budget_after=usage._apify_budget())
    for e in result["events"]:
        console.print(f"  · {e}")
    console.print(f"✓ {result['drafted']} drafts ready for review — run {run.id} in Run history", style="green")


@leads_app.command("list")
def list_leads():
    with db.Session() as s:
        leads = s.query(db.Lead).order_by(db.Lead.fit_score.desc().nullslast()).all()
    table = Table(title=f"{len(leads)} leads")
    table.add_column("id")
    table.add_column("name")
    table.add_column("score", justify="right")
    table.add_column("status")
    for l in leads:
        table.add_row(str(l.id), l.name, str(l.fit_score or "—"), l.status)
    console.print(table)


@leads_app.command("qualify")
def qualify_cmd(all_leads: bool = typer.Option(False, "--all")):
    if all_leads:
        with db.Session() as s:
            ids = [l.id for l in s.query(db.Lead).filter(db.Lead.status == "researched").all()]
        for i in ids:
            qualify.qualify_lead(i)
        console.print(f"✓ scored {len(ids)} leads", style="green")
    else:
        with db.Session() as s:
            ids = [l.id for l in s.query(db.Lead).filter(db.Lead.status == "researched").all()]
        for i in ids:
            lead = qualify.qualify_lead(i)
            console.print(f"{lead.name}: {lead.fit_score}/100 → {lead.status}")


@leads_app.command("draft")
def draft_cmd(all_leads: bool = typer.Option(False, "--all"), min_score: int = 40):
    if all_leads:
        with db.Session() as s:
            ids = [l.id for l in s.query(db.Lead).filter(
                db.Lead.status == "qualified", db.Lead.fit_score >= min_score).all()]
        for i in ids:
            outreach.draft_first_email(i)
        console.print(f"✓ drafted {len(ids)} emails — review in dashboard", style="green")
    else:
        with db.Session() as s:
            ids = [l.id for l in s.query(db.Lead).filter(db.Lead.status == "qualified").all()]
        console.print(f"Qualified leads without drafts: {ids}. Use --all.")


reply_app = typer.Typer(help="Reply agent")


@reply_app.command("simulate")
def simulate(
    from_email: str = typer.Argument(..., help="Prospect email (must match a lead)"),
    body: str = typer.Argument(..., help="The reply text"),
    subject: str = typer.Argument("Re: Ledgerwise", help="Subject"),
):
    """Feed an inbound reply through the full agent (rules, classify, act)."""
    from agents import reply_agent
    result = reply_agent.handle_inbound_email(from_email, subject, body)
    console.print_json(json.dumps(result, default=str))


calls_app = typer.Typer(help="Cal.com booking")


@calls_app.command("event-types")
def event_types():
    """List your Cal.com event types — copy the numeric id into CALCOM_EVENT_TYPE_ID."""
    from integrations import calcom
    try:
        data = calcom._get("/event-types")
        items = data if isinstance(data, list) else data.get("event-types", [])
        if not items:
            console.print("No event types found — create one at app.cal.com/event-types", style="yellow")
            return
        for ev in items:
            title = ev.get("title", "?")
            dur = ev.get("length", "?")
            console.print(f"  id={ev.get('id')}  {title} ({dur} min)")
    except calcom.CalcomError as e:
        console.print(f"✗ {e}", style="red")


@calls_app.command("slots")
def slots():
    from integrations import calcom
    try:
        for s in calcom.available_slots(max_slots=12):
            console.print(f"  {s['start']}  ({s['end']})")
    except calcom.CalcomError as e:
        console.print(f"✗ {e}", style="red")


gtm_app = typer.Typer(help="One GTM platform — routes goals to the right pipeline")


@gtm_app.command("run")
def gtm_run(
    goal: str = typer.Argument(..., help="e.g. 'find 10 leads' or 'propose content'"),
    target: int = typer.Option(30, help="Lead target for lead goals"),
):
    """Route a goal through the LangGraph GTM orchestrator."""
    from orchestration import gtm
    result = gtm.run_goal(goal, target=target)
    for e in result.get("events", []):
        console.print(f"  · {e}")
    if result.get("errors"):
        console.print(f"✗ {result['errors']}", style="red")
    elif result.get("error"):
        console.print(f"✗ {result['error']}", style="red")
    else:
        console.print(f"✓ done: {result.get('action')}", style="green")
