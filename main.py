"""CLI entry point. Subcommands:
  init              — create the SQLite database
  generate-month    — plan and generate 15 posts for the next month
  generate-post     — quick single-post generation for any topic
  publish-now       — publish any posts whose scheduled_for has passed
  poll-comments     — one-shot comment fetch + AI reply pass
  run               — long-running scheduler (publishes + polls)
  post <id>         — publish a single post to a single platform
  preview <id>      — show what a post would look like on each platform
  bucket            — brand image bucket management
  plan              — monthly content planning and voting
  r2                — Cloudflare R2 object storage (upload, list, delete, sync)
  serve             — start the FastAPI dashboard server (dev)
  agent run <goal>  — run a goal through the AI agent orchestrator
  agent status      — show registered agents and health
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from core import content_generator, db, scheduler
from core.config import settings

app = typer.Typer(help="Social automation CLI")
console = Console()


@app.command()
def init():
    """Create the SQLite database and required directories."""
    db.init_db()
    console.print(f"✓ DB ready at {db.DB_PATH}", style="green")


# Typer converts underscores to hyphens for command names
@app.command("generate-month")
def generate_month_cmd(
    year: Optional[int] = typer.Option(None),
    month: Optional[int] = typer.Option(None),
    from_plan: bool = typer.Option(False, "--from-plan", help="Use team-approved ideas only"),
):
    """Plan and generate a month of content (default: next month)."""
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    posts = content_generator.generate_month(year, month, from_plan=from_plan)
    console.print(f"✓ Generated {len(posts)} posts", style="green")


bucket_app = typer.Typer(help="Brand image bucket — ingest team reference visuals")
plan_app = typer.Typer(help="Monthly plan — propose ideas, vote, then generate")


@bucket_app.command("ingest")
def bucket_ingest(
    force: bool = typer.Option(False, help="Re-extract even if already ingested"),
    path: Optional[str] = typer.Option(None, "--path", "-p", help="File or folder"),
):
    """Extract image metadata from brand bucket (vision)."""
    from core import brand_bucket
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    p = Path(path) if path else settings.bucket_dir
    if p.is_file():
        assets = [brand_bucket.ingest_path(p, force=force)]
    else:
        assets = brand_bucket.ingest_directory(p, force=force)
    console.print(f"✓ Ingested {len(assets)} image(s)", style="green")


@bucket_app.command("list")
def bucket_list(limit: int = 20):
    """List ingested bucket assets."""
    from core import brand_bucket
    assets = brand_bucket.list_assets(limit=limit)
    if not assets:
        console.print("Bucket empty — drop images in brand/bucket/ and run bucket ingest", style="yellow")
        return
    t = Table(title="Brand image bucket")
    t.add_column("ID", style="cyan")
    t.add_column("File", style="white")
    t.add_column("Tags", style="dim")
    t.add_column("Description", style="white", overflow="fold")
    for a in assets:
        t.add_row(
            str(a.id), a.filename, a.tags or "",
            (a.description or "")[:80],
        )
    console.print(t)


@bucket_app.command("show")
def bucket_show(asset_id: int):
    """Show full metadata for one bucket asset."""
    from core.brand_context import asset_detail
    detail = asset_detail(asset_id)
    if not detail:
        console.print(f"No asset #{asset_id}", style="red")
        raise typer.Exit(1)
    console.print(detail)


@bucket_app.command("note")
def bucket_note(asset_id: int, text: str):
    """Add manual team context to a bucket asset."""
    from core import brand_bucket
    asset = brand_bucket.set_team_note(asset_id, text)
    if not asset:
        console.print(f"No asset #{asset_id}", style="red")
        raise typer.Exit(1)
    console.print(f"✓ Note saved on #{asset_id}", style="green")


@plan_app.command("propose")
def plan_propose(
    year: Optional[int] = typer.Option(None),
    month: Optional[int] = typer.Option(None),
    count: Optional[int] = typer.Option(None, help="Number of ideas (default: POSTS_PER_MONTH)"),
):
    """Propose monthly post ideas using brand context + bucket (for team vote)."""
    from core import planning
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    plan = planning.propose_ideas(year, month, count=count)
    console.print(
        f"✓ Proposed ideas for {plan.year}-{plan.month:02d} — run `plan list` to vote",
        style="green",
    )


@plan_app.command("list")
def plan_list(
    status: Optional[str] = typer.Option(None, help="Filter: proposed, approved, rejected"),
    year: Optional[int] = typer.Option(None),
    month: Optional[int] = typer.Option(None),
):
    """List post ideas for the monthly plan."""
    from core import planning
    plan = planning.get_plan(year, month)
    if not plan:
        console.print("No plan yet — run `plan propose`", style="yellow")
        raise typer.Exit(0)
    ideas = planning.list_ideas(plan_id=plan.id, status=status)
    t = Table(title=f"Plan {plan.year}-{plan.month:02d} ({plan.status})")
    t.add_column("ID", style="cyan")
    t.add_column("Day", style="dim")
    t.add_column("Status", style="green")
    t.add_column("Category", style="white")
    t.add_column("Title", style="white", overflow="fold")
    t.add_column("Angle", style="dim", overflow="fold")
    for i in ideas:
        t.add_row(
            str(i.id), str(i.day_of_month or "-"), i.status,
            i.category or "", i.title or "", (i.angle or "")[:60],
        )
    console.print(t)
    approved = sum(1 for i in ideas if i.status == "approved")
    console.print(
        f"\nApproved: {approved}/{settings.posts_per_month} needed for finalize",
        style="dim",
    )


@plan_app.command("vote")
def plan_vote(
    idea_id: int,
    decision: str = typer.Argument(..., help="approve or reject"),
    note: str = typer.Option("", help="Optional vote note"),
):
    """Approve or reject a proposed post idea."""
    from core import planning
    try:
        planning.vote_idea(idea_id, decision, note=note)
    except (LookupError, ValueError) as e:
        console.print(str(e), style="red")
        raise typer.Exit(1)
    console.print(f"✓ Idea #{idea_id} → {decision}", style="green")


@plan_app.command("finalize")
def plan_finalize(
    year: Optional[int] = typer.Option(None),
    month: Optional[int] = typer.Option(None),
):
    """Lock the plan after enough ideas are approved."""
    from core import planning
    try:
        plan = planning.finalize_plan(year, month)
    except RuntimeError as e:
        console.print(str(e), style="red")
        raise typer.Exit(1)
    console.print(
        f"✓ Plan {plan.year}-{plan.month:02d} approved — run generate-month --from-plan",
        style="green",
    )


@app.command("guidelines")
def show_guidelines():
    """Show brand guidelines loaded from brand/guidelines.md."""
    from core.brand_context import load_guidelines, load_team_notes
    g = load_guidelines()
    n = load_team_notes()
    console.print(g or "(empty — edit brand/guidelines.md)", markup=False)
    if n:
        console.print("\n--- Team notes ---\n", style="dim")
        console.print(n, markup=False)


app.add_typer(bucket_app, name="bucket")
app.add_typer(plan_app, name="plan")


@app.command("publish-now")
def publish_now():
    """Publish every post whose scheduled_for has passed."""
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    scheduler._publish_due_posts()
    console.print("✓ Publish pass complete", style="green")


@app.command()
def poll_comments():
    """Run one comment-fetch + AI-reply pass."""
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    scheduler._poll_comments()
    console.print("✓ Comment pass complete", style="green")


@app.command()
def run():
    """Long-running scheduler. Ctrl+C to stop."""
    scheduler.run_blocking()


@app.command()
def preview(post_id: int):
    """Show what a post will look like on each platform."""
    with db.Session() as s:
        p = s.get(db.Post, post_id)
        if not p:
            console.print(f"No post with id {post_id}", style="red")
            raise typer.Exit(1)
        t = Table(title=f"Post {p.id} — scheduled {p.scheduled_for}")
        t.add_column("Platform", style="cyan")
        t.add_column("Text", style="white")
        t.add_row("X", p.x_text or "")
        t.add_row("LinkedIn", p.linkedin_text or "")
        t.add_row("Instagram", p.instagram_caption or "")
        t.add_row("TikTok", p.tiktok_caption or "")
        console.print(t)
        if p.image_path and Path(p.image_path).exists():
            console.print(f"\nImage: {p.image_path}", style="dim")
        if p.video_path and Path(p.video_path).exists():
            console.print(f"Video: {p.video_path}", style="dim")


@app.command("outstand-accounts")
def outstand_accounts():
    """List social accounts connected in Outstand."""
    from core.outstand_client import OutstandClient, OutstandError
    try:
        client = OutstandClient()
        accounts = client.list_social_accounts()
    except OutstandError as e:
        console.print(str(e), style="red")
        raise typer.Exit(1)
    if not accounts:
        console.print("No accounts connected — link them in the Outstand dashboard.", style="yellow")
        raise typer.Exit(0)
    t = Table(title="Outstand connected accounts")
    t.add_column("ID", style="cyan")
    t.add_column("Network", style="green")
    t.add_column("Username", style="white")
    for a in accounts:
        t.add_row(str(a.get("id", "")), a.get("network", ""), a.get("username", ""))
    console.print(t)


@app.command("list")
def list_posts(limit: int = 20, only_unscheduled: bool = False):
    """List recent posts."""
    with db.Session() as s:
        q = s.query(db.Post).order_by(db.Post.scheduled_for.desc())
        if only_unscheduled:
            q = q.filter(
                db.Post.posted_x == False,  # noqa: E712
                db.Post.posted_instagram == False,  # noqa: E712
                db.Post.posted_linkedin == False,  # noqa: E712
                db.Post.posted_tiktok == False,  # noqa: E712
            )
        rows = q.limit(limit).all()
        t = Table(title=f"Last {len(rows)} posts")
        t.add_column("ID", style="cyan")
        t.add_column("Scheduled", style="dim")
        t.add_column("X", style="green")
        t.add_column("IG", style="green")
        t.add_column("LI", style="green")
        t.add_column("TT", style="green")
        for r in rows:
            t.add_row(
                str(r.id),
                r.scheduled_for.strftime("%Y-%m-%d %H:%M") if r.scheduled_for else "-",
                "✓" if r.posted_x else "·",
                "✓" if r.posted_instagram else "·",
                "✓" if r.posted_linkedin else "·",
                "✓" if r.posted_tiktok else "·",
            )
        console.print(t)


# ── Agent subcommand group ────────────────────────────────────────────

agent_app = typer.Typer(help="Multi-agent system — decompose goals into sub-tasks")


@agent_app.command("run")
def agent_run(goal: str):
    """Run any goal through the orchestrator."""
    import asyncio
    from agents.orchestrator import OrchestratorAgent
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    orchestrator = OrchestratorAgent()
    result = asyncio.run(orchestrator.run(goal))
    if result.success:
        console.print(f"✓ {result.summary}", style="green")
    else:
        console.print(f"✗ {result.error}", style="red")


@agent_app.command("status")
def agent_status():
    """Show registered agents and their health."""
    from agents.orchestrator import OrchestratorAgent
    orchestrator = OrchestratorAgent()
    agents = orchestrator.registered_agents()
    if not agents:
        console.print("No agents registered yet", style="yellow")
    else:
        console.print("Registered agents:", style="green")
        for a in agents:
            console.print(f"  • {a}")


app.add_typer(agent_app, name="agent")

# Ledgerwise lead platform
from core.leads_cli import leads_app, reply_app, calls_app, gtm_app  # noqa: E402
app.add_typer(leads_app, name="leads")
app.add_typer(reply_app, name="reply")
app.add_typer(calls_app, name="calls")
app.add_typer(gtm_app, name="gtm")

# ── R2 subcommand group ─────────────────────────────────────────────

r2_app = typer.Typer(help="Cloudflare R2 object storage — upload, list, delete, sync")


@r2_app.command("upload")
def r2_upload(
    key: str = typer.Argument(..., help="R2 object key (e.g. brand/logo.png)"),
    path: str = typer.Argument(..., help="Local file path"),
    public: bool = typer.Option(True, help="Set public-read ACL"),
):
    """Upload a file to Cloudflare R2."""
    from integrations.cloudflare.r2 import R2Client, R2Error
    try:
        r2 = R2Client()
        url = r2.upload(key, Path(path), make_public=public)
        console.print(f"✓ Uploaded → {url}", style="green")
    except R2Error as e:
        console.print(f"✗ {e}", style="red")
        raise typer.Exit(1)


@r2_app.command("list")
def r2_list(
    prefix: str = typer.Argument("", help="Prefix filter (e.g. brand/)"),
):
    """List objects in R2 under an optional prefix."""
    from integrations.cloudflare.r2 import R2Client, R2Error
    try:
        r2 = R2Client()
        objects = r2.list(prefix=prefix)
    except R2Error as e:
        console.print(f"✗ {e}", style="red")
        raise typer.Exit(1)
    if not objects:
        console.print("No objects found.", style="yellow")
        return
    t = Table(title=f"R2 objects — prefix '{prefix}'")
    t.add_column("Key", style="cyan")
    t.add_column("Size", style="white")
    t.add_column("Modified", style="dim")
    for o in objects:
        size = f"{o['size'] // 1024} KB" if o["size"] >= 1024 else f"{o['size']} B"
        t.add_row(o["key"], size, o["modified"][:19])
    console.print(t)


@r2_app.command("delete")
def r2_delete(key: str = typer.Argument(..., help="R2 object key to delete")):
    """Delete an object from Cloudflare R2."""
    from integrations.cloudflare.r2 import R2Client, R2Error
    try:
        r2 = R2Client()
        r2.delete(key)
        console.print(f"✓ Deleted r2://{key}", style="green")
    except R2Error as e:
        console.print(f"✗ {e}", style="red")
        raise typer.Exit(1)


@r2_app.command("sync")
def r2_sync(
    prefix: str = typer.Argument(..., help="R2 prefix (e.g. generated/images/)"),
    local_dir: str = typer.Argument(..., help="Local directory to upload"),
):
    """Upload all files from a local directory to R2."""
    from integrations.cloudflare.r2 import R2Client, R2Error
    try:
        r2 = R2Client()
        count = r2.sync_directory(Path(local_dir), prefix)
        console.print(f"✓ Synced {count} files to r2://{prefix}", style="green")
    except R2Error as e:
        console.print(f"✗ {e}", style="red")
        raise typer.Exit(1)


app.add_typer(r2_app, name="r2")


@app.command()
def serve(
    host: str = "127.0.0.1",
    port: int = 8000,
    reload: bool = False,
):
    """Start the FastAPI dashboard server."""
    import uvicorn
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    console.print(f"Starting API server at [cyan]http://{host}:{port}[/]", style="green")
    console.print(f"API docs at [cyan]http://{host}:{port}/docs[/]", style="dim")
    uvicorn.run("api.app:app", host=host, port=port, reload=reload, log_level="info")


# ── Quick generation command ─────────────────────────────────────────

@app.command("generate-post")
def generate_post_cmd(
    topic: str = typer.Argument(..., help="Post topic or angle"),
    platform: str = typer.Option("all", "--platform", "-p",
                                  help="Target platform: linkedin, facebook, instagram, tiktok, reddit, x, all"),
    media: str = typer.Option("auto", "--media", "-m",
                               help="Media type: image, video, carousel, document, link, text, auto"),
    subreddit: str = typer.Option(None, "--subreddit", "-sr",
                                   help="Target subreddit (required for reddit platform)"),
):
    """Generate a post for a specific platform with platform-aware formatting."""
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    from core import llm

    platform_specs = {
        "linkedin": {"emoji": "💼", "name": "LinkedIn", "media": ["image", "document", "none"]},
        "facebook": {"emoji": "👍", "name": "Facebook", "media": ["image", "video", "carousel", "none"]},
        "instagram": {"emoji": "📸", "name": "Instagram", "media": ["image", "carousel", "reel", "none"]},
        "tiktok": {"emoji": "🎵", "name": "TikTok", "media": ["video", "image", "none"]},
        "reddit": {"emoji": "👤", "name": "Reddit", "media": ["text", "link", "image"]},
        "x": {"emoji": "🐦", "name": "X / Twitter", "media": ["image", "none"]},
    }

    if platform == "all":
        if subreddit:
            console.print("[yellow]--subreddit is ignored when generating for all platforms[/]")
        t = Table(title=f"Post ideas for: {topic[:60]}")
        t.add_column("Platform", style="cyan")
        t.add_column("Caption", style="white", overflow="fold")
        captions = llm.generate_platform_captions(topic)
        for plat in ("x", "linkedin", "instagram", "tiktok"):
            spec = platform_specs.get(plat, {})
            label = f"{spec.get('emoji', '')} {spec.get('name', plat)}"
            t.add_row(label, captions.get(plat, "")[:200])
        console.print(t)
        return

    if platform not in platform_specs:
        console.print(f"[red]Unknown platform: {platform}. Choose from: {', '.join(platform_specs.keys())}[/]")
        raise typer.Exit(1)

    if platform == "reddit" and not subreddit:
        console.print("[red]--subreddit is required for reddit posts (e.g., --subreddit halalinvesting)[/]")
        raise typer.Exit(1)

    spec = platform_specs[platform]
    caption = llm.generate_single_caption(topic, platform)

    media_note = ""
    if media != "auto":
        valid_media = spec["media"]
        if media not in valid_media:
            console.print(f"[yellow]Warning: '{media}' not typical for {platform}. Typical: {', '.join(valid_media)}[/]")
        media_note = f"\n[dim]Media: {media}[/]"

    reddit_note = f"\n[dim]Subreddit: r/{subreddit}[/]" if subreddit else ""
    header = f"[bold]{spec['emoji']} {spec['name']} post[/bold]"
    console.print(f"{header}\n{reddit_note}{media_note}\n\n{caption}")


if __name__ == "__main__":
    app()
