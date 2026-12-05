from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from api.planning import router as planning_router, ideas_router
from api.leads import router as leads_router
from api.threads import router as threads_router
from api.calls import router as calls_router
from api.webhooks import router as webhooks_router
from api.drafts import router as drafts_router
from api.runs import router as runs_router
from api.settings import router as settings_router

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from core import db
    db.init_db()
    log.info("Database initialized")
    # A run that is still 'running' at startup means its process died
    # (server restart mid-run) — no thread is behind it anymore. Mark it.
    from core import usage
    from core import db as _db
    with _db.Session() as s:
        stale = s.query(_db.DiscoveryRun).filter(_db.DiscoveryRun.status == "running").all()
        for run in stale:
            run.status = "error"
            run.finished_at = db.datetime.now(db.timezone.utc)
            run.error = "server restarted while the run was in progress"
        if stale:
            s.commit()
            log.warning(f"Marked {len(stale)} interrupted run(s) as errored at startup")
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Ledgerwise GTM Platform API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(planning_router, prefix="/api")
    app.include_router(ideas_router, prefix="/api")
    app.include_router(leads_router, prefix="/api")
    app.include_router(threads_router, prefix="/api")
    app.include_router(calls_router, prefix="/api")
    app.include_router(webhooks_router)  # webhooks at root — external services POST here
    app.include_router(drafts_router, prefix="/api")
    app.include_router(runs_router, prefix="/api")
    app.include_router(settings_router, prefix="/api")

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    # Production: serve the built dashboard (dashboard/dist) from FastAPI.
    import os
    dist = os.path.join(os.path.dirname(os.path.dirname(__file__)), "dashboard", "dist")
    if os.path.isdir(dist):
        from fastapi.responses import FileResponse
        from fastapi.staticfiles import StaticFiles

        app.mount("/assets", StaticFiles(directory=os.path.join(dist, "assets")), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str):
            if full_path.startswith(("api/", "webhooks/")):
                raise HTTPException(404, "not found")
            file_path = os.path.join(dist, full_path)
            if full_path and os.path.isfile(file_path):
                return FileResponse(file_path)
            return FileResponse(os.path.join(dist, "index.html"))

    return app


app = create_app()
