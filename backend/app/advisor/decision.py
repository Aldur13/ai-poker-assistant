"""EV-based decision engine: pot odds, per-action EV, legal-action-aware recommendation."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Action(str, Enum):
    FOLD = "FOLD"
    CHECK = "CHECK"
    CALL = "CALL"
    RAISE = "RAISE"


@dataclass(frozen=True)
class DecisionInput:
    equity: float  # hero's MC-estimated pot share (win + split credit)
    pot: float  # pot size before hero acts (includes any bet hero must call)
    to_call: float  # 0 if hero faces no bet
    std_error: float = 0.0  # MC standard error on equity, feeds confidence
    raise_amount: float | None = None  # chips hero adds beyond to_call if raising; default pot-sized
    opponent_fold_prob: float = 0.40  # P(opponent folds to the raise), parameterizable


@dataclass(frozen=True)
class Decision:
    recommendation: Action
    ev_by_action: dict[str, float]
    confidence: float
    legal_actions: tuple[Action, ...]


class DecisionEngine:
    def evaluate(self, inp: DecisionInput) -> Decision:
        if not (0.0 <= inp.equity <= 1.0):
            raise ValueError("equity must be in [0, 1]")
        if inp.pot < 0 or inp.to_call < 0:
            raise ValueError("pot and to_call must be non-negative")

        legal: list[Action] = [Action.FOLD]
        ev: dict[str, float] = {Action.FOLD.value: 0.0}

        # EV(call)/EV(check): equity*(pot+to_call) - to_call. to_call==0 reduces to equity*pot (checking is free).
        passive_ev = inp.equity * (inp.pot + inp.to_call) - inp.to_call
        if inp.to_call > 0:
            legal.append(Action.CALL)
            ev[Action.CALL.value] = passive_ev
        else:
            legal.append(Action.CHECK)
            ev[Action.CHECK.value] = passive_ev

        raise_amount = inp.raise_amount if inp.raise_amount is not None else max(inp.pot, 1.0)
        if raise_amount > 0:
            fold_prob = inp.opponent_fold_prob
            # If opponent folds: hero nets whatever was already in the middle (pot already
            # includes opponent's to_call contribution).
            ev_fold_branch = inp.pot + inp.to_call
            # If opponent calls the raise (assumed to match hero's extra raise_amount):
            # final pot = pot + to_call (hero matches) + 2*raise_amount (hero's raise + opponent's call).
            hero_cost_if_called = inp.to_call + raise_amount
            called_pot = inp.pot + inp.to_call + 2 * raise_amount
            ev_called_branch = inp.equity * called_pot - hero_cost_if_called
            raise_ev = fold_prob * ev_fold_branch + (1 - fold_prob) * ev_called_branch
            legal.append(Action.RAISE)
            ev[Action.RAISE.value] = raise_ev

        best_action = max(legal, key=lambda a: ev[a.value])

        sorted_evs = sorted(ev.values(), reverse=True)
        margin = sorted_evs[0] - sorted_evs[1] if len(sorted_evs) > 1 else sorted_evs[0]
        precision = 1.0 / (1.0 + inp.std_error * 20)
        margin_component = min(1.0, margin / max(inp.pot, 1.0))
        confidence = max(0.0, min(1.0, 0.5 * precision + 0.5 * margin_component))

        return Decision(
            recommendation=best_action,
            ev_by_action=ev,
            confidence=confidence,
            legal_actions=tuple(legal),
        )
