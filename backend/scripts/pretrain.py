"""Headless demo-DB pre-trainer: runs a learning-enabled self-play sim directly against
SimRunner/Trainer (no HTTP layer, no uvicorn) and persists the resulting policy/bluff/
opponent tables + hand history to the SQLite DB pointed at by POKER_DB_PATH (or
backend/poker.db by default). Exists so the shipped demo doesn't start from a cold policy
table — see backend/poker.pretrained.db and db/database.py's first-run seeding.

Usage (from backend/, with the venv active):
    python scripts/pretrain.py --hands 50000 --seats 6 --seed 42

Seat 0 is always the LearningAgent (so it's the one accumulating the policy table that
/api/stats/learning and the demo reads); remaining seats rotate through the rule-based
opponent pool for variety in what the LearningAgent has to adapt to.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

# Allow `python scripts/pretrain.py` to import `app.*` regardless of cwd.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import repo  # noqa: E402
from app.db.database import SessionLocal, init_db  # noqa: E402
from app.learning.trainer import Trainer  # noqa: E402
from app.sim.agents import (  # noqa: E402
    Agent,
    CallingStation,
    LearningAgent,
    LooseAggressive,
    RandomAgent,
    TightPassive,
)
from app.sim.game import HandRecord  # noqa: E402
from app.sim.runner import SimRunner  # noqa: E402

OPPONENT_ROTATION: list[type[Agent]] = [RandomAgent, TightPassive, LooseAggressive, CallingStation]
PERSIST_EVERY = 500  # hands between SQLite batch flushes; matches routes_simulate.py's cadence


def _build_agents(n_seats: int, trainer: Trainer) -> tuple[dict[int, Agent], dict[int, str]]:
    if n_seats < 2:
        raise ValueError("need at least 2 seats")
    agents: dict[int, Agent] = {0: LearningAgent(trainer.policy, bluff=trainer.bluff, profiler=trainer.profiler)}
    seat_names: dict[int, str] = {0: "Learning"}
    for seat in range(1, n_seats):
        cls = OPPONENT_ROTATION[(seat - 1) % len(OPPONENT_ROTATION)]
        agent = cls()
        agents[seat] = agent
        seat_names[seat] = agent.name
    return agents, seat_names


def _flush(pending: list[HandRecord], trainer: Trainer, seat_names: dict[int, str]) -> None:
    if not pending:
        return
    with SessionLocal() as session:
        repo.bulk_insert_hands(session, pending, source="pretrain", seat_names=seat_names)
        repo.save_policy(session, trainer.policy)
        repo.save_bluff(session, trainer.bluff)
        repo.save_opponents(session, trainer.profiler)
    pending.clear()


def main() -> None:
    ap = argparse.ArgumentParser(description="Pre-train the demo policy DB via headless self-play.")
    ap.add_argument("--hands", type=int, default=50_000, help="number of hands to play (default: 50000)")
    ap.add_argument("--seats", type=int, default=6, help="number of seats at the table (default: 6)")
    ap.add_argument("--seed", type=int, default=None, help="RNG seed for reproducibility (default: none)")
    args = ap.parse_args()

    init_db()
    with SessionLocal() as session:
        policy = repo.load_policy(session)
        bluff = repo.load_bluff(session)
        profiler = repo.load_opponents(session)
    trainer = Trainer(policy=policy, bluff=bluff, profiler=profiler)

    agents, seat_names = _build_agents(args.seats, trainer)
    pending: list[HandRecord] = []

    def _sink(record: HandRecord) -> None:
        trainer.observe(record, seat_names)
        pending.append(record)
        if len(pending) >= PERSIST_EVERY:
            _flush(pending, trainer, seat_names)

    runner = SimRunner(agents=agents, seed=args.seed, hand_sink=_sink)

    def _progress(stats) -> None:  # noqa: ANN001 - SimRunner.SimStats, not worth importing just for the hint
        print(f"  {stats.hands_played:>7,} hands played  |  {stats.hands_per_sec:6.0f} hands/sec", flush=True)

    print(f"Pre-training {args.hands:,} hands, {args.seats} seats, seed={args.seed}...")
    start = time.monotonic()
    stats = runner.run(args.hands, progress_every=max(1, args.hands // 20), on_progress=_progress)
    _flush(pending, trainer, seat_names)
    elapsed = time.monotonic() - start

    print()
    print(f"Done: {stats.hands_played:,} hands in {elapsed:.1f}s ({stats.hands_played / elapsed:.0f} hands/sec)")
    print(f"Policy states learned: {trainer.policy.states_learned:,}")
    print(f"Bluff success rate:    {trainer.bluff.overall_success_rate():.1%}")
    learning_net = stats.agents[0].net_chips
    print(f"Learning agent (seat 0) net chips: {learning_net:+,} over {stats.agents[0].hands_played:,} hands")


if __name__ == "__main__":
    main()
