"""CLI entry point. Subcommands:
  init              — create the database (SQLite, or Postgres via DATABASE_URL)
  serve             — start the FastAPI server (API + dashboard)
  leads             — lead platform: discover, list, qualify, draft
  reply             — reply agent: feed a fake inbound reply through the graph
  calls             — show the real Cal.com slots we can offer
  gtm               — route a goal through the LangGraph GTM orchestrator
  plan              — content planning: propose ideas, vote, finalize, generate
  agent run <goal>  — run a goal through the AI agent orchestrator
  agent status      — show registered agents and health
"""
from __future__ import annotations

import logging

import typer
from rich.console import Console

from core import db
from core.config import settings

app = typer.Typer(help="Ledgerwise GTM platform CLI")
console = Console()


@app.command()
def init():
    """Create the database (SQLite locally, Supabase Postgres when configured) and directories."""
    db.init_db()
    console.print(f"✓ DB ready: {db.describe()}", style="green")


@app.command()
def serve(
    host: str = "0.0.0.0",
    port: int = 8000,
):
    """Start the FastAPI server (API + built dashboard)."""
    import uvicorn
    uvicorn.run("api.app:app", host=host, port=port)


# Ledgerwise lead platform + GTM orchestration
from core.leads_cli import leads_app, reply_app, calls_app, gtm_app  # noqa: E402
app.add_typer(leads_app, name="leads")
app.add_typer(reply_app, name="reply")
app.add_typer(calls_app, name="calls")
app.add_typer(gtm_app, name="gtm")

# Content planning (Ledgerwise's own social content)
from core.plan_cli import plan_app  # noqa: E402
app.add_typer(plan_app, name="plan")


if __name__ == "__main__":
    app()
