"""DB round-trip: save the learning tables, reload into fresh in-memory structures,
assert identical rows. Uses an isolated on-disk SQLite file per test (tests/conftest.py
already redirects the *default* engine, but these tests build their own engine so they
don't depend on that env var / import order at all).
"""
from __future__ import annotations

import random

from app.db import repo
from app.db.database import create_engine_and_session, init_db
from app.learning.bluff import BluffTracker
from app.learning.opponents import OpponentProfile, OpponentProfiler
from app.learning.policy import PolicyTable
from app.learning.trainer import Trainer
from app.sim.agents import LearningAgent, RandomAgent
from app.sim.game import GameEngine


def _session_factory(tmp_path):
    engine, session_factory = create_engine_and_session(tmp_path / "roundtrip.db")
    init_db(engine)
    return session_factory


def test_policy_bluff_opponents_round_trip(tmp_path):
    session_factory = _session_factory(tmp_path)

    policy = PolicyTable()
    policy.update("S1", "FOLD", -1.0)
    policy.update("S1", "RAISE", 25.0)
    policy.update("S2", "CALL", 4.5)

    bluff = BluffTracker()
    bluff.record("B1", success=True, chip_return=12.0)
    bluff.record("B1", success=False, chip_return=-6.0)

    profiler = OpponentProfiler()
    profiler._profiles["Hero"] = OpponentProfile(
        "Hero", hands_played=10, vpip_hands=6, pfr_hands=3, bets_raises=4, calls=2
    )

    with session_factory() as session:
        repo.save_policy(session, policy)
        repo.save_bluff(session, bluff)
        repo.save_opponents(session, profiler)

    with session_factory() as session:
        reloaded_policy = repo.load_policy(session)
        reloaded_bluff = repo.load_bluff(session)
        reloaded_profiler = repo.load_opponents(session)

    assert sorted(reloaded_policy.to_rows()) == sorted(policy.to_rows())
    assert sorted(reloaded_bluff.to_rows()) == sorted(bluff.to_rows())
    assert sorted(reloaded_profiler.to_rows()) == sorted(profiler.to_rows())


def test_bulk_insert_hands_and_learning_curve(tmp_path):
    session_factory = _session_factory(tmp_path)

    policy = PolicyTable()
    trainer = Trainer(policy=policy)
    seat_names = {0: "Learning", 1: "Random"}
    agents = {
        0: LearningAgent(policy, bluff=trainer.bluff, profiler=trainer.profiler, seat_names=seat_names),
        1: RandomAgent(),
    }
    engine = GameEngine(small_blind=1, big_blind=2, rng=random.Random(3))
    records = []
    for h in range(40):
        stacks = {0: 200, 1: 200}
        record = engine.play_hand(h, agents, stacks, button_seat=h % 2)
        trainer.observe(record, seat_names=seat_names)
        records.append(record)

    with session_factory() as session:
        repo.bulk_insert_hands(session, records, source="sim", seat_names=seat_names)
        curve = repo.learning_curve(session, agent_name="Learning", max_points=10)

    assert len(curve) > 0
    assert curve[-1]["hand_number"] <= 40
    for point in curve:
        assert 0.0 <= point["win_rate_cumulative"] <= 1.0
        assert 0.0 <= point["win_rate_window"] <= 1.0
