"""Simulation run control: start/stop/snapshot. Runs execute in a background thread with
an in-memory run registry — no persistence yet (Phase 5 adds SQLite hand-history storage)."""
from __future__ import annotations

import threading
import uuid

from fastapi import APIRouter, HTTPException

from ..schemas import (
    SimulateSnapshot,
    SimulateStartRequest,
    SimulateStartResponse,
    SimulateStopRequest,
)
from ..sim.agents import Agent, CallingStation, LooseAggressive, RandomAgent, TightPassive
from ..sim.runner import SimRunner

router = APIRouter()

AGENT_FACTORIES: dict[str, type[Agent]] = {
    "random": RandomAgent,
    "tight_passive": TightPassive,
    "loose_aggressive": LooseAggressive,
    "calling_station": CallingStation,
}


class RunHandle:
    def __init__(self, runner: SimRunner) -> None:
        self.runner = runner
        self.thread: threading.Thread | None = None
        self.status = "running"  # running | stopped | done


RUNS: dict[str, RunHandle] = {}
_registry_lock = threading.Lock()


def _build_agents(agent_types: list[str]) -> dict[int, Agent]:
    agents: dict[int, Agent] = {}
    for i, t in enumerate(agent_types):
        factory = AGENT_FACTORIES.get(t.lower())
        if factory is None:
            valid = ", ".join(sorted(AGENT_FACTORIES))
            raise HTTPException(status_code=422, detail=f"unknown agent_type {t!r}; valid: {valid}")
        agents[i] = factory()
    return agents


@router.post("/api/simulate/start", response_model=SimulateStartResponse)
def start_simulation(req: SimulateStartRequest) -> SimulateStartResponse:
    agents = _build_agents(req.agent_types)
    runner = SimRunner(agents=agents, seed=req.seed)
    run_id = uuid.uuid4().hex[:12]
    handle = RunHandle(runner)

    def _worker() -> None:
        try:
            runner.run(req.n_hands, progress_every=25)
        finally:
            handle.status = "stopped" if runner.stop_requested else "done"

    thread = threading.Thread(target=_worker, daemon=True, name=f"sim-{run_id}")
    handle.thread = thread
    with _registry_lock:
        RUNS[run_id] = handle
    thread.start()
    return SimulateStartResponse(run_id=run_id)


@router.post("/api/simulate/stop")
def stop_simulation(req: SimulateStopRequest) -> dict[str, str]:
    handle = RUNS.get(req.run_id)
    if handle is None:
        raise HTTPException(status_code=404, detail="unknown run_id")
    handle.runner.stop()
    return {"status": "stopping"}


@router.get("/api/simulate/{run_id}", response_model=SimulateSnapshot)
def get_snapshot(run_id: str) -> SimulateSnapshot:
    handle = RUNS.get(run_id)
    if handle is None:
        raise HTTPException(status_code=404, detail="unknown run_id")
    return SimulateSnapshot(status=handle.status, **handle.runner.snapshot())
