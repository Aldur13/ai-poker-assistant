"""Simulation run control: start/stop/snapshot. Runs execute in a background thread with
an in-memory run registry. When `learning_enabled`, hands are also fed to the shared
process-wide Trainer (app.api.learning_state) and batched into backend/poker.db every
PERSIST_EVERY hands (and once more at the end) — not per hand, since SQLite writes are
comparatively slow and must stay off the sim's hot path.
"""
from __future__ import annotations

import threading
import uuid

from fastapi import APIRouter, HTTPException

from ..db import repo
from ..db.database import SessionLocal
from ..learning.trainer import Trainer
from ..schemas import (
    SimulateSnapshot,
    SimulateStartRequest,
    SimulateStartResponse,
    SimulateStopRequest,
)
from ..sim.agents import Agent, CallingStation, LearningAgent, LooseAggressive, RandomAgent, TightPassive
from ..sim.game import HandRecord
from ..sim.runner import SimRunner
from . import learning_state

router = APIRouter()

PERSIST_EVERY = 200  # hands between SQLite batch flushes for a learning-enabled run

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


def _seat_names(agent_types: list[str]) -> dict[int, str]:
    return {i: learning_state.AGENT_DISPLAY_NAME.get(t.lower(), t) for i, t in enumerate(agent_types)}


def _build_agents(agent_types: list[str], trainer: Trainer | None, seat_names: dict[int, str]) -> dict[int, Agent]:
    agents: dict[int, Agent] = {}
    for i, t in enumerate(agent_types):
        key = t.lower()
        if key == "learning":
            if trainer is None:
                raise HTTPException(
                    status_code=422, detail="agent_type 'learning' requires learning_enabled=true"
                )
            agents[i] = LearningAgent(
                trainer.policy, bluff=trainer.bluff, profiler=trainer.profiler, seat_names=seat_names
            )
            continue
        factory = AGENT_FACTORIES.get(key)
        if factory is None:
            valid = ", ".join(sorted([*AGENT_FACTORIES, "learning"]))
            raise HTTPException(status_code=422, detail=f"unknown agent_type {t!r}; valid: {valid}")
        agents[i] = factory()
    return agents


def _flush(pending: list[HandRecord], trainer: Trainer, seat_names: dict[int, str]) -> None:
    if not pending:
        return
    with SessionLocal() as session:
        repo.bulk_insert_hands(session, pending, source="sim", seat_names=seat_names)
        repo.save_policy(session, trainer.policy)
        repo.save_bluff(session, trainer.bluff)
        repo.save_opponents(session, trainer.profiler)
    pending.clear()


@router.post("/api/simulate/start", response_model=SimulateStartResponse)
def start_simulation(req: SimulateStartRequest) -> SimulateStartResponse:
    seat_names = _seat_names(req.agent_types)
    trainer = learning_state.get_trainer() if req.learning_enabled else None
    agents = _build_agents(req.agent_types, trainer, seat_names)
    run_id = uuid.uuid4().hex[:12]

    hand_sink = None
    pending: list[HandRecord] = []
    if req.learning_enabled and trainer is not None:
        with SessionLocal() as session:
            repo.create_sim_run(session, run_id, config=req.model_dump())

        def _sink(record: HandRecord) -> None:
            trainer.observe(record, seat_names)
            pending.append(record)
            if len(pending) >= PERSIST_EVERY:
                _flush(pending, trainer, seat_names)

        hand_sink = _sink

    runner = SimRunner(agents=agents, seed=req.seed, hand_sink=hand_sink)
    handle = RunHandle(runner)

    def _worker() -> None:
        try:
            runner.run(req.n_hands, progress_every=25)
        finally:
            final_status = "stopped" if runner.stop_requested else "done"
            # Flush before flipping status to a terminal value — a client polling
            # /api/simulate/{run_id} treats "done"/"stopped" as the signal that it's safe
            # to read /api/stats/learning|opponents, so the DB write must land first.
            if req.learning_enabled and trainer is not None:
                _flush(pending, trainer, seat_names)
                with SessionLocal() as session:
                    repo.update_sim_run(
                        session, run_id, games_played=runner.stats.hands_played, status=final_status
                    )
            handle.status = final_status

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
