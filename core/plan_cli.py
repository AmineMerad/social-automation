"""Content planning CLI — propose ideas, vote, finalize, generate captions.

  plan propose            propose ideas for the next month
  plan list               show ideas and their vote status
  plan vote <id> approve  approve an idea (optionally --note "...")
  plan vote <id> reject   reject an idea
  plan finalize           lock the plan once enough ideas are approved
  plan generate           generate caption drafts from approved ideas
"""
from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from core import content_generator, planning

plan_app = typer.Typer(help="Content plan — propose ideas, vote, then generate captions")
console = Console()


@plan_app.command("propose")
def propose(
    count: int = typer.Option(None, help="How many ideas (default: monthly setting)"),
):
    plan = planning.propose_ideas(count=count)
    console.print(f"✓ Proposed ideas in plan {plan.year}-{plan.month:02d} — vote with `plan vote`", style="green")


@plan_app.command("list")
def list_ideas():
    plan = planning.get_plan()
    if not plan:
        console.print("No plan yet — run `plan propose` first", style="yellow")
        return
    table = Table(title=f"Plan {plan.year}-{plan.month:02d} ({plan.status})")
    table.add_column("id")
    table.add_column("day")
    table.add_column("title")
    table.add_column("status")
    for i in sorted(plan.ideas, key=lambda x: (x.day_of_month or 0, x.id)):
        table.add_row(str(i.id), str(i.day_of_month), i.title, i.status)
    console.print(table)


@plan_app.command("vote")
def vote(
    idea_id: int,
    decision: str,
    note: str = typer.Option("", help="Optional note"),
):
    idea = planning.vote_idea(idea_id, decision, note=note)
    console.print(f"✓ Idea {idea_id} → {idea.status}", style="green")


@plan_app.command("finalize")
def finalize():
    plan = planning.finalize_plan()
    console.print(f"✓ Plan {plan.year}-{plan.month:02d} finalized", style="green")


@plan_app.command("generate")
def generate():
    posts = content_generator.generate_month_from_plan()
    console.print(f"✓ Drafted captions for {len(posts)} posts", style="green")
