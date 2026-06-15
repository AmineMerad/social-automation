from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.posts import router as posts_router
from api.planning import router as planning_router, ideas_router
from api.assets import router as assets_router
from api.stats import router as stats_router

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from core import db
    db.init_db()
    log.info("Database initialized")
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Social Automation API",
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

    app.include_router(posts_router, prefix="/api")
    app.include_router(planning_router, prefix="/api")
    app.include_router(ideas_router, prefix="/api")
    app.include_router(assets_router, prefix="/api")
    app.include_router(stats_router, prefix="/api")

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()
