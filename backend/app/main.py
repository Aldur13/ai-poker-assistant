"""FastAPI app entrypoint. Run with: uvicorn app.main:app --reload --port 8000"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import routes_analyze, routes_deck, routes_simulate, routes_stats, ws
from .db.database import init_db

app = FastAPI(title="AI Texas Hold'em Poker Assistant")

init_db()  # idempotent create_all; ensures poker.db has all learning tables before first use

# Permissive CORS for localhost dev only (Vite default port 5173 + fallbacks).
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_analyze.router)
app.include_router(routes_deck.router)
app.include_router(routes_simulate.router)
app.include_router(routes_stats.router)
app.include_router(ws.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
