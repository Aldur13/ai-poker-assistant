"""Learning sanity check (plan's "Learning (sanity)" testing requirement): a LearningAgent
trained on several thousand self-play hands against weak opponents should (a) come out
chip-ahead of those opponents by a clear margin, and (b) show a higher fold rate for
weak-hand early-position preflop states than for strong-hand early-position states.

Uses 4 RandomAgents (a 5-handed table) rather than the plan's literal "3 RandomAgents" —
5-handed is the smallest table where the EARLY position label actually exists (see
abstraction.position_class's docstring: 3- and 4-handed tables only produce
BLINDS/LATE), which (b) needs.

Each hand resets every seat to a fixed 200-chip stack ("duplicate" style) instead of
letting stacks roll forward cash-game style. A rolling stack lets one early lucky
double-up compound into a runaway variance snowball (verified empirically: with rolling
stacks, which single seat "wins" this test was seed-dependent), which swamps the
structural skill edge this test is trying to isolate over a few thousand hands.
"""
from __future__ import annotations

import random

from app.learning.policy import PolicyTable
from app.learning.trainer import Trainer
from app.sim.agents import LearningAgent, RandomAgent
from app.sim.game import GameEngine

N_HANDS = 5000
N_RANDOM_OPPONENTS = 4
SEED = 2024


def test_learning_agent_beats_random_agents_and_learns_to_fold_weak_early_hands():
    policy = PolicyTable()
    trainer = Trainer(policy=policy)
    seat_names = {0: "Learning", **{i: "Random" for i in range(1, N_RANDOM_OPPONENTS + 1)}}

    agents = {
        0: LearningAgent(
            policy,
            bluff=trainer.bluff,
            profiler=trainer.profiler,
            seat_names=seat_names,
            epsilon_start=0.30,
            epsilon_min=0.02,
            epsilon_decay_decisions=8000,
        )
    }
    for i in range(1, N_RANDOM_OPPONENTS + 1):
        agents[i] = RandomAgent()

    engine = GameEngine(small_blind=1, big_blind=2, rng=random.Random(SEED))
    net_chips_total = {s: 0 for s in agents}
    button = 0

    for h in range(N_HANDS):
        stacks = {s: 200 for s in agents}  # duplicate-style: fresh stack every hand
        record = engine.play_hand(h, agents, stacks, button)
        button = (button + 1) % len(agents)
        trainer.observe(record, seat_names=seat_names)
        for seat, delta in record.net_chips.items():
            net_chips_total[seat] += delta

    learning_net = net_chips_total[0]
    random_mean = sum(net_chips_total[i] for i in range(1, N_RANDOM_OPPONENTS + 1)) / N_RANDOM_OPPONENTS
    margin = learning_net - random_mean

    # Empirically ~100k-140k over 5000 hands across several seeds; 20k is a wide safety
    # margin against run-to-run variance while still being a strong, non-trivial bar.
    assert margin > 20_000, f"learning_net={learning_net} random_mean={random_mean} margin={margin}"

    fold_v_bottom = total_v_bottom = 0
    fold_v_top = total_v_top = 0
    for state_key, action, visits, _total_return, _avg_return in policy.to_rows():
        if state_key.startswith("PREFLOP|S0|EARLY|"):
            total_v_bottom += visits
            if action == "FOLD":
                fold_v_bottom += visits
        elif state_key.startswith("PREFLOP|S4|EARLY|"):
            total_v_top += visits
            if action == "FOLD":
                fold_v_top += visits

    assert total_v_bottom > 0 and total_v_top > 0  # both buckets got visited enough to compare
    fold_rate_bottom = fold_v_bottom / total_v_bottom
    fold_rate_top = fold_v_top / total_v_top

    # Empirically ~0.20 vs ~0.11-0.14 across seeds; 0.03 is a conservative floor for the gap.
    assert fold_rate_bottom > fold_rate_top + 0.03, (
        f"bottom-bucket fold rate {fold_rate_bottom:.3f} not clearly above "
        f"top-bucket fold rate {fold_rate_top:.3f}"
    )
