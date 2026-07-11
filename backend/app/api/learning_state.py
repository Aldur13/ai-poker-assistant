"""Process-wide learning state: one PolicyTable/BluffTracker/OpponentProfiler (wrapped in
a Trainer), shared across simulate runs within this process and loaded from/persisted to
backend/poker.db so training accumulates across runs and survives restarts. Loaded lazily
on first use rather than at import time (keeps a plain `import app.main` cheap, and lets
tests override POKER_DB_PATH before the first DB touch).
"""
from __future__ import annotations

import threading

from ..db import repo
from ..db.database import SessionLocal, init_db
from ..learning.trainer import Trainer

_trainer: Trainer | None = None
_lock = threading.Lock()

# Agent-type request string -> the Agent subclass's `.name` (used as the persisted
# opponent-profile key / decisions.agent_name and, for "learning" seats, the LearningAgent's
# own view of who its neighbors are for the bluff opponent-style-majority lookup).
AGENT_DISPLAY_NAME: dict[str, str] = {
    "random": "Random",
    "tight_passive": "TightPassive",
    "loose_aggressive": "LooseAggressive",
    "calling_station": "CallingStation",
    "learning": "Learning",
}


def get_trainer() -> Trainer:
    global _trainer
    with _lock:
        if _trainer is None:
            init_db()
            with SessionLocal() as session:
                policy = repo.load_policy(session)
                bluff = repo.load_bluff(session)
                profiler = repo.load_opponents(session)
            _trainer = Trainer(policy=policy, bluff=bluff, profiler=profiler)
        return _trainer


def persist(trainer: Trainer) -> None:
    with SessionLocal() as session:
        repo.save_policy(session, trainer.policy)
        repo.save_bluff(session, trainer.bluff)
        repo.save_opponents(session, trainer.profiler)
