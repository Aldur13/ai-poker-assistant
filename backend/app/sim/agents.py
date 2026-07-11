"""Rule-based poker agents. Deliberately cheap heuristics only — no per-decision Monte
Carlo (the sim needs to comfortably exceed 10k hands/min headless). Chen-formula
percentile gates preflop play; made-hand class + draw-outs gate postflop play.
Constructor thresholds are each agent's "skill level" — tune freely.

Phase 5 seam: add `class LearningAgent(Agent)` here. It should consult
app.learning.policy.PolicyTable (state-key -> action EV) instead of fixed thresholds,
using this same ActionView/ActionDecision contract, so it drops into SimRunner/routes
unchanged.
"""
from __future__ import annotations

import random
from abc import ABC, abstractmethod

from ..engine.draws import detect_draws, total_unique_outs
from ..engine.evaluator import evaluate_hand
from ..engine.ranges import RangeModel
from .betting import Action, ActionDecision, ActionView

# treys hand_class strings, ordinal-ranked worst to best.
_HAND_CLASS_STRENGTH = {
    "High Card": 0,
    "Pair": 1,
    "Two Pair": 2,
    "Three of a Kind": 3,
    "Straight": 4,
    "Flush": 5,
    "Full House": 6,
    "Four of a Kind": 7,
    "Straight Flush": 8,
    "Royal Flush": 8,
}


class Agent(ABC):
    """Decision policy for one seat. Should return an action present in
    view.legal_actions — the engine sanitizes/clamps defensively, but well-behaved
    agents shouldn't rely on that."""

    name: str = "Agent"

    @abstractmethod
    def act(self, view: ActionView, rng: random.Random) -> ActionDecision: ...


def _made_hand_strength(view: ActionView) -> int:
    """0..8 ordinal strength of the best made hand so far; -1 preflop (no board yet)."""
    if not view.board:
        return -1
    return _HAND_CLASS_STRENGTH[evaluate_hand(list(view.hole), view.board).hand_class]


def _draw_outs(view: ActionView) -> int:
    """Cheap draw-outs count; detect_draws only supports flop/turn (3 or 4 board cards)."""
    if len(view.board) not in (3, 4):
        return 0
    return total_unique_outs(detect_draws(list(view.hole), view.board))


def _preflop_percentile(view: ActionView) -> float:
    """Smallest top-X% bucket containing hero's hand — lower is stronger (AA ~ 0.6, 72o = 100)."""
    hand = RangeModel.canonical_hand(view.hole[0], view.hole[1])
    return RangeModel.percentile(hand)


def _bet_to(view: ActionView, fraction_of_pot: float) -> int:
    """Size a bet/raise as a fraction of the pot, clamped into the legal window."""
    lo = view.min_raise_to if view.min_raise_to is not None else 0
    hi = view.max_raise_to if view.max_raise_to is not None else lo
    target = round(view.pot * fraction_of_pot)
    return max(lo, min(hi, target))


def _fold_or_check(legal: frozenset[Action]) -> ActionDecision:
    return ActionDecision(Action.CHECK if Action.CHECK in legal else Action.FOLD)


def _call_or_check(legal: frozenset[Action]) -> ActionDecision:
    return ActionDecision(Action.CALL if Action.CALL in legal else Action.CHECK)


class RandomAgent(Agent):
    """Weighted-random over legal actions — not uniform, to avoid a degenerate all-shove sim."""

    name = "Random"

    def __init__(self, aggression: float = 0.25) -> None:
        self.aggression = aggression  # relative weight on BET/RAISE when legal

    def act(self, view: ActionView, rng: random.Random) -> ActionDecision:
        weights = {
            Action.FOLD: 0.15,
            Action.CHECK: 1.0,
            Action.CALL: 0.6,
            Action.BET: self.aggression,
            Action.RAISE: self.aggression,
        }
        options = list(view.legal_actions)
        choice = rng.choices(options, weights=[weights[a] for a in options], k=1)[0]
        if choice in (Action.BET, Action.RAISE):
            return ActionDecision(choice, _bet_to(view, rng.choice([0.5, 0.75, 1.0])))
        return ActionDecision(choice)


class TightPassive(Agent):
    """Narrow preflop range, rarely raises, folds to aggression without real strength."""

    name = "TightPassive"

    def __init__(self, preflop_pct: float = 15.0, value_bet_strength: int = 2) -> None:
        self.preflop_pct = preflop_pct
        self.value_bet_strength = value_bet_strength  # min made-hand ordinal to bet/raise for value

    def act(self, view: ActionView, rng: random.Random) -> ActionDecision:
        legal = view.legal_actions
        if not view.board:
            if _preflop_percentile(view) > self.preflop_pct:
                return _fold_or_check(legal)
            if Action.RAISE in legal and _preflop_percentile(view) <= self.preflop_pct / 3:
                return ActionDecision(Action.RAISE, _bet_to(view, 0.75))
            return _call_or_check(legal)

        strength = _made_hand_strength(view)
        outs = _draw_outs(view)
        if strength >= self.value_bet_strength and (Action.BET in legal or Action.RAISE in legal):
            action = Action.BET if Action.BET in legal else Action.RAISE
            return ActionDecision(action, _bet_to(view, 0.6))
        if strength >= 1 or outs >= 8:
            return _call_or_check(legal)
        if view.to_call == 0:
            return ActionDecision(Action.CHECK)
        return ActionDecision(Action.FOLD)


class LooseAggressive(Agent):
    """Wide preflop range, bets/raises often regardless of exact strength — some bluffing."""

    name = "LooseAggressive"

    def __init__(self, preflop_pct: float = 55.0, bluff_freq: float = 0.3) -> None:
        self.preflop_pct = preflop_pct
        self.bluff_freq = bluff_freq

    def act(self, view: ActionView, rng: random.Random) -> ActionDecision:
        legal = view.legal_actions
        if not view.board:
            if _preflop_percentile(view) > self.preflop_pct:
                return _fold_or_check(legal)
            aggressive_legal = Action.RAISE in legal or Action.BET in legal
            if aggressive_legal and (rng.random() < 0.6 or _preflop_percentile(view) <= 20):
                action = Action.RAISE if Action.RAISE in legal else Action.BET
                return ActionDecision(action, _bet_to(view, 1.0))
            return _call_or_check(legal)

        strength = _made_hand_strength(view)
        outs = _draw_outs(view)
        aggressive_legal = Action.BET in legal or Action.RAISE in legal
        wants_to_bet = strength >= 1 or outs >= 4 or rng.random() < self.bluff_freq
        if aggressive_legal and wants_to_bet:
            action = Action.BET if Action.BET in legal else Action.RAISE
            return ActionDecision(action, _bet_to(view, rng.choice([0.6, 1.0])))
        if strength >= 1 or outs >= 4 or view.to_call == 0:
            return _call_or_check(legal)
        if rng.random() < 0.2:  # occasional float with air
            return _call_or_check(legal)
        return ActionDecision(Action.FOLD)


class CallingStation(Agent):
    """Calls almost everything within a stack-fraction cap; rarely raises or folds."""

    name = "CallingStation"

    def __init__(self, preflop_pct: float = 70.0, max_call_fraction_of_stack: float = 0.6) -> None:
        self.preflop_pct = preflop_pct
        self.max_call_fraction_of_stack = max_call_fraction_of_stack

    def act(self, view: ActionView, rng: random.Random) -> ActionDecision:
        legal = view.legal_actions
        if not view.board and _preflop_percentile(view) > self.preflop_pct:
            return _fold_or_check(legal)

        if view.to_call > 0 and view.stack > 0:
            call_fraction = view.to_call / (view.stack + view.to_call)
            if call_fraction > self.max_call_fraction_of_stack:
                strength = _made_hand_strength(view) if view.board else -1
                if strength < 2:
                    return ActionDecision(Action.FOLD)
        return _call_or_check(legal)
