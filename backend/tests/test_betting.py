"""Betting mechanics: legal-action computation, min-raise reopening rule, side pots."""
from __future__ import annotations

from app.sim.betting import Action, ActionDecision, BettingRound, build_side_pots, compute_legal_actions


def test_check_legal_call_and_fold_illegal_when_no_bet_faced():
    legal = compute_legal_actions(stack=100, street_contributed=0, current_bet=0, min_raise_size=2, can_reraise=True)
    assert legal.actions == {Action.CHECK, Action.BET}
    assert legal.call_amount == 0


def test_call_and_fold_legal_check_illegal_when_facing_a_bet():
    legal = compute_legal_actions(stack=100, street_contributed=0, current_bet=10, min_raise_size=10, can_reraise=True)
    assert legal.actions == {Action.FOLD, Action.CALL, Action.RAISE}
    assert legal.call_amount == 10
    assert legal.min_raise_to == 20
    assert legal.max_raise_to == 100


def test_short_stack_call_only_no_raise_option():
    # stack (5) <= to_call (10): can only call all-in or fold, never raise.
    legal = compute_legal_actions(stack=5, street_contributed=0, current_bet=10, min_raise_size=10, can_reraise=True)
    assert legal.actions == {Action.FOLD, Action.CALL}
    assert legal.call_amount == 5
    assert legal.min_raise_to is None


def test_cannot_reraise_flag_removes_raise_option():
    legal = compute_legal_actions(stack=100, street_contributed=0, current_bet=10, min_raise_size=10, can_reraise=False)
    assert Action.RAISE not in legal.actions
    assert Action.CALL in legal.actions


def test_min_raise_reopening_rule():
    """A short (sub-min) all-in raise doesn't reopen betting for players who already
    acted at the lower level, but a player who hasn't acted yet can still raise."""
    order = [0, 1, 2]
    stacks = {0: 90, 1: 15, 2: 100}  # seat0 already called 10 earlier; seat1 shoves short; seat2 is fresh
    total_contributed = {0: 0, 1: 0, 2: 0}
    round_ = BettingRound(order, stacks, total_contributed, current_bet=10, min_raise_size=10)

    # seat0 calls the standing 10-bet (contributed reaches 10, has "acted").
    round_.street_contributed[0] = 10
    round_.stacks[0] = 90
    round_.total_contributed[0] = 10
    round_.acted.add(0)

    # seat1 shoves all-in for 15 total — a raise of only 5, less than the 10 min-raise size.
    legal1 = round_.legal_actions_for(1)
    assert legal1.max_raise_to == 15
    round_.apply(1, ActionDecision(Action.RAISE, 15))
    assert round_.current_bet == 15
    assert round_.reopened is False

    # seat2 has NOT acted yet this street — still gets a full RAISE option despite the short raise.
    legal2 = round_.legal_actions_for(2)
    assert Action.RAISE in legal2.actions
    assert legal2.min_raise_to == 25  # min_raise_size unchanged (10) since the raise wasn't full

    # seat0 already acted before the short raise — now restricted to fold/call only.
    legal0 = round_.legal_actions_for(0)
    assert Action.RAISE not in legal0.actions
    assert legal0.actions == {Action.FOLD, Action.CALL}


def test_full_raise_reopens_action_for_everyone():
    order = [0, 1, 2]
    stacks = {0: 100, 1: 100, 2: 100}
    total_contributed = {0: 0, 1: 0, 2: 0}
    round_ = BettingRound(order, stacks, total_contributed, current_bet=10, min_raise_size=10)
    round_.acted.add(0)  # seat0 already called earlier
    round_.street_contributed[0] = 10
    round_.stacks[0] = 90
    round_.total_contributed[0] = 10

    round_.apply(1, ActionDecision(Action.RAISE, 30))  # full raise: increment 20 >= min_raise_size 10
    assert round_.reopened is True
    assert round_.min_raise_size == 20

    legal0 = round_.legal_actions_for(0)
    assert Action.RAISE in legal0.actions  # reopened -> even a seat that already acted can raise again


def test_build_side_pots_layers_three_way_all_in():
    contributions = {0: 50, 1: 100, 2: 200}
    pots = build_side_pots(contributions, folded=set())
    assert sum(p.amount for p in pots) == 350
    assert [p.amount for p in pots] == [150, 100, 100]
    assert [p.eligible_seats for p in pots] == [frozenset({0, 1, 2}), frozenset({1, 2}), frozenset({2})]


def test_build_side_pots_excludes_folded_seats_from_eligibility():
    contributions = {0: 50, 1: 100, 2: 200}
    pots = build_side_pots(contributions, folded={0})
    assert sum(p.amount for p in pots) == 350  # folded seat's chips still fund the pots
    for pot in pots:
        assert 0 not in pot.eligible_seats  # but it can never win them


def test_build_side_pots_single_level_is_one_pot():
    contributions = {0: 20, 1: 20, 2: 20}
    pots = build_side_pots(contributions, folded=set())
    assert len(pots) == 1
    assert pots[0].amount == 60
    assert pots[0].eligible_seats == frozenset({0, 1, 2})
