"""FastAPI app entrypoint. Run with: uvicorn app.main:app --reload --port 8000

Dev mode (two servers, Vite on :5173 proxying to this one) needs nothing extra here. Single-
server / packaging mode: once `frontend/dist` has been built (`npm run build`), this module
also mounts it and serves the SPA directly from this same origin/port — see run_app.py,
the intended entry point for that mode (and eventually a PyInstaller executable).
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request

from . import paths
from .api import routes_analyze, routes_deck, routes_simulate, routes_stats, ws
from .db.database import init_db

app = FastAPI(title="AI Texas Hold'em Poker Assistant")

init_db()  # idempotent create_all; ensures poker.db has all learning tables before first use

# Permissive CORS for localhost dev only (Vite default port 5173 + fallbacks). Irrelevant in
# single-server mode since same-origin requests never hit CORS at all.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Last-resort handler: turns any uncaught exception into the same clean
    `{"detail": ...}` JSON shape the frontend's api/client.ts already expects from
    HTTPException/validation errors, instead of a bare 500 with an HTML/traceback body."""
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


app.include_router(routes_analyze.router)
app.include_router(routes_deck.router)
app.include_router(routes_simulate.router)
app.include_router(routes_stats.router)
app.include_router(ws.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def _resolve_static_dir() -> Path | None:
    """Robustly locate the built frontend (`frontend/dist`'s contents):
    1. `POKER_STATIC_DIR` env var, if set — explicit override for packaging.
    2. Frozen (PyInstaller) layout: `static/` bundled under `sys._MEIPASS`.
    3. Dev-repo layout: backend/app/main.py -> parents[2] == poker-assistant/, sibling
       `frontend/dist/`.
    4. Packaged layout: a `static/` directory placed next to this file (e.g. a manual
       packaging step that doesn't set POKER_STATIC_DIR).
    Returns None (and single-server mode is simply inactive) if nothing is found — the two-
    server dev workflow is unaffected either way.
    """
    override = os.environ.get("POKER_STATIC_DIR")
    if override:
        p = Path(override)
        return p if p.is_dir() else None

    if paths.is_frozen():
        frozen_static = paths.bundle_dir() / "static"
        if frozen_static.is_dir():
            return frozen_static

    dev_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dev_dist.is_dir():
        return dev_dist

    packaged = Path(__file__).resolve().parent / "static"
    if packaged.is_dir():
        return packaged

    return None


STATIC_DIR = _resolve_static_dir()

if STATIC_DIR is not None:
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="spa-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str) -> FileResponse:
        # Never mask a legitimately-missing API/WS route behind the SPA shell — a typo'd
        # endpoint or an unknown run_id should still 404 as JSON, not as index.html.
        if full_path.startswith("api/") or full_path.startswith("ws/"):
            raise HTTPException(status_code=404, detail="not found")
        candidate = STATIC_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(STATIC_DIR / "index.html")
