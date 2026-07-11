"""SimRunner: throughput benchmark and stats aggregation shape."""
from __future__ import annotations

import time

from app.sim.agents import CallingStation, LooseAggressive, RandomAgent, TightPassive
from app.sim.runner import SimRunner


def _make_runner(seed: int = 1) -> SimRunner:
    agents = {0: RandomAgent(), 1: TightPassive(), 2: LooseAggressive(), 3: CallingStation()}
    return SimRunner(agents, seed=seed)


def test_benchmark_throughput_exceeds_1000_hands_per_60_seconds():
    """Target is >10k hands/min headless; this asserts a generous 1,000-hands-in-60s floor."""
    runner = _make_runner()
    start = time.perf_counter()
    stats = runner.run(1000, progress_every=1000)
    elapsed = time.perf_counter() - start
    assert stats.hands_played == 1000
    assert elapsed < 60.0


def test_stats_aggregation_shape_and_totals():
    runner = _make_runner(seed=2)
    stats = runner.run(300, progress_every=300)
    assert stats.hands_played == 300
    assert set(stats.agents.keys()) == {0, 1, 2, 3}
    for seat, st in stats.agents.items():
        assert st.hands_played == 300
        assert 0 <= st.hands_won <= 300
        assert 0 <= st.vpip_hands <= 300
    assert len(stats.recent_hands) <= 5


def test_snapshot_is_json_serializable_shape():
    runner = _make_runner(seed=3)
    runner.run(50, progress_every=50)
    snap = runner.snapshot()
    assert snap["hands_played"] == 50
    assert len(snap["agents"]) == 4
    for a in snap["agents"]:
        assert set(a.keys()) == {"seat", "name", "hands_played", "hands_won", "net_chips", "win_rate", "vpip"}
    assert len(snap["recent_hands"]) <= 5
    for h in snap["recent_hands"]:
        assert set(h.keys()) == {"hand_number", "board", "pot", "winners"}


def test_stop_flag_halts_run_early():
    runner = _make_runner(seed=4)

    def _stop_after_ten(stats):
        if stats.hands_played >= 10:
            runner.stop()

    stats = runner.run(10_000, progress_every=1, on_progress=_stop_after_ten)
    assert stats.hands_played < 10_000
    assert runner.stop_requested is True


def test_rebuy_keeps_all_seats_playable_over_many_hands():
    runner = SimRunner({0: RandomAgent(), 1: RandomAgent()}, seed=5, starting_stack=10)
    stats = runner.run(500, progress_every=500)
    assert stats.hands_played == 500
    assert all(runner.stacks[s] > 0 for s in runner.stacks)  # nobody stuck at 0 between hands
