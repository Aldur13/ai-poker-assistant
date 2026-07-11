"""Full-hand engine: chip conservation, scripted side pots, blind posting/button rotation."""
from __future__ import annotations

import random

import pytest

from app.sim.agents import Agent, CallingStation, LooseAggressive, RandomAgent, TightPassive
from app.sim.betting import Action, ActionDecision, ActionView
from app.sim.game import GameEngine


class AllInAgent(Agent):
    """Always shoves when it can, otherwise calls/checks — forces side-pot scenarios."""

    name = "AllIn"

    def act(self, view: ActionView, rng: random.Random) -> ActionDecision:
        legal = view.legal_actions
        if Action.RAISE in legal or Action.BET in legal:
            action = Action.RAISE if Action.RAISE in legal else Action.BET
            return ActionDecision(action, view.max_raise_to)
        return ActionDecision(Action.CALL if Action.CALL in legal else Action.CHECK)


class FoldAgent(Agent):
    """Folds whenever legal, otherwise checks — used to script uncontested-pot hands."""

    name = "Fold"

    def act(self, view: ActionView, rng: random.Random) -> ActionDecision:
        legal = view.legal_actions
        return ActionDecision(Action.FOLD if Action.FOLD in legal else Action.CHECK)


def test_scripted_3way_all_in_builds_correct_side_pots():
    engine = GameEngine(small_blind=1, big_blind=2, rng=random.Random(1))
    agents = {0: AllInAgent(), 1: AllInAgent(), 2: AllInAgent()}
    stacks = {0: 50, 1: 100, 2: 200}

    record = engine.play_hand(0, agents, stacks, button_seat=0)

    assert sum(record.final_stacks.values()) == sum(record.starting_stacks.values()) == 350
    assert sum(record.winners.values()) == 350
    # each seat shoved its entire starting stack, so contribution levels are exactly 50/100/200.
    assert len(record.pots) == 3
    amounts = sorted(p.amount for p in record.pots)
    assert amounts == [100, 100, 150]
    eligible_sets = {frozenset(p.eligible_seats) for p in record.pots}
    assert eligible_sets == {frozenset({0, 1, 2}), frozenset({1, 2}), frozenset({2})}
    # seat 0 (shortest stack) can only ever win the main pot it's eligible for.
    assert record.winners.get(0, 0) <= 150


@pytest.mark.parametrize("button_seat", [0, 1])
def test_blind_posting_and_button_rotation_heads_up(button_seat):
    engine = GameEngine(small_blind=1, big_blind=2, rng=random.Random(5))
    agents = {0: FoldAgent(), 1: FoldAgent()}
    stacks = {0: 200, 1: 200}

    record = engine.play_hand(0, agents, stacks, button_seat=button_seat)

    other = 1 - button_seat
    # heads-up: button posts SB and acts first preflop; folds to BB, who wins the blinds uncontested.
    assert record.net_chips[button_seat] == -1
    assert record.net_chips[other] == 1
    assert record.winners == {other: 3}


def test_blind_posting_and_button_rotation_three_handed():
    engine = GameEngine(small_blind=1, big_blind=2, rng=random.Random(9))
    agents = {0: FoldAgent(), 1: FoldAgent(), 2: FoldAgent()}
    stacks = {0: 200, 1: 200, 2: 200}

    for button_seat in (0, 1, 2):
        record = engine.play_hand(0, agents, dict(stacks), button_seat=button_seat)
        sb_seat = (button_seat + 1) % 3
        bb_seat = (button_seat + 2) % 3
        utg_seat = button_seat
        # UTG and SB fold for free (no incentive), BB wins the blinds uncontested without acting.
        assert record.net_chips[utg_seat] == 0
        assert record.net_chips[sb_seat] == -1
        assert record.net_chips[bb_seat] == 1
        assert record.winners == {bb_seat: 3}
        assert sum(record.final_stacks.values()) == sum(record.starting_stacks.values())


def _run_seeded_session(n_players: int, n_hands: int, seed: int) -> None:
    """Runs a full session with rebuys, asserting PER-HAND chip conservation (rebuys
    legitimately inject fresh chips into the system, so only per-hand totals — not the
    session grand total — must stay constant)."""
    engine = GameEngine(small_blind=1, big_blind=2, rng=random.Random(seed))
    agent_classes = [RandomAgent, TightPassive, LooseAggressive, CallingStation]
    agents = {i: agent_classes[i % len(agent_classes)]() for i in range(n_players)}
    stacks = {i: 200 for i in range(n_players)}
    button_seat = 0
    total_rebuys = 0

    for hand_no in range(n_hands):
        for s in stacks:
            if stacks[s] <= 0:
                stacks[s] = 200
                total_rebuys += 1
        starting_total = sum(stacks.values())
        record = engine.play_hand(hand_no, agents, dict(stacks), button_seat)
        assert sum(record.final_stacks.values()) == starting_total  # per-hand conservation
        stacks = dict(record.final_stacks)
        button_seat = (button_seat + 1) % n_players

    assert sum(stacks.values()) == 200 * n_players + 200 * total_rebuys


@pytest.mark.parametrize("n_players", [2, 3, 4, 6])
def test_chip_conservation_random_agents_many_hands(n_players):
    _run_seeded_session(n_players, n_hands=500, seed=2024 + n_players)


def test_chip_conservation_2000_random_agent_hands_seeded():
    _run_seeded_session(n_players=4, n_hands=2000, seed=777)
