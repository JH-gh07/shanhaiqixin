"""OPC 身心疗愈 Demo — FastAPI entrypoint.

Run: uvicorn server.main:app --reload --port 8000
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config
from .api import context, demo, execution, feedback, history, home, plan, sessions, skills
from .container import build_container


def create_app() -> FastAPI:
    app = FastAPI(title="OPC 身心疗愈 Demo", version="0.1.0")

    @app.middleware("http")
    async def prevent_stale_client_assets(request, call_next):
        response = await call_next(request)
        path = request.url.path
        if path == "/" or path.endswith((".html", ".js", ".css")):
            response.headers["Cache-Control"] = "no-store, max-age=0"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.container = build_container()

    app.include_router(home.router, prefix="/api/v1")
    app.include_router(history.router, prefix="/api/v1")
    app.include_router(demo.router, prefix="/api/v1")
    app.include_router(context.router, prefix="/api/v1")
    app.include_router(plan.router, prefix="/api/v1")
    app.include_router(execution.router, prefix="/api/v1")
    app.include_router(feedback.router, prefix="/api/v1")
    app.include_router(skills.router, prefix="/api/v1")
    app.include_router(sessions.router, prefix="/api/v1")

    if config.RAW_ROOT.exists():
        app.mount("/media/music", StaticFiles(directory=str(config.RAW_ROOT)), name="music")

    if config.CLIENT_DIR.exists():
        app.mount("/", StaticFiles(directory=str(config.CLIENT_DIR), html=True), name="client")

    return app


app = create_app()
