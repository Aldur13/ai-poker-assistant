"""WS /ws/simulation/{run_id}: streams progress ticks (hands played, per-agent stats,
hands/sec, recent hand summaries) until the run finishes or the client disconnects."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .routes_simulate import RUNS

router = APIRouter()

TICK_INTERVAL_SECONDS = 0.3


@router.websocket("/ws/simulation/{run_id}")
async def simulation_ws(websocket: WebSocket, run_id: str) -> None:
    await websocket.accept()
    handle = RUNS.get(run_id)
    if handle is None:
        await websocket.send_json({"type": "error", "detail": "unknown run_id"})
        await websocket.close()
        return

    try:
        while True:
            snap = handle.runner.snapshot()
            await websocket.send_json({"type": "tick", "status": handle.status, **snap})
            if handle.status in ("done", "stopped"):
                break
            await asyncio.sleep(TICK_INTERVAL_SECONDS)
    except WebSocketDisconnect:
        pass
