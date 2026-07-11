"""Betting-round mechanics: legal-action computation, min-raise rule, and layered
side-pot construction from whole-hand contributions. Chips are integers throughout —
NLHE stacks/pots are whole chips, and integer arithmetic sidesteps float-equality bugs
in the side-pot layering below.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from ..engine.cards import Card


class Action(str, Enum):
    FOLD = "FOLD"
    CHECK = "CHECK"
    CALL = "CALL"
    BET = "BET"
    RAISE = "RAISE"


@dataclass(frozen=True)
class ActionDecision:
    """An agent's chosen action. `to_amount` is the total street-level contribution the
    player wants to reach after this action (poker parlance "raise to X"); ignored for
    FOLD/CHECK/CALL, where the engine computes the exact amount."""

    action: Action
    to_amount: int = 0


@dataclass(frozen=True)
class LegalActions:
    actions: frozenset[Action]
    call_amount: int  # chips needed to call (0 when CHECK is legal instead)
    min_raise_to: int | None  # min total street-level for BET/RAISE; None if neither legal
    max_raise_to: int | None  # all-in ceiling for BET/RAISE; None if neither legal


@dataclass(frozen=True)
class Pot:
    amount: int
    eligible_seats: frozenset[int]


@dataclass(frozen=True)
class ActionView:
    """Read-only snapshot an agent sees when it's asked to act."""

    seat: int
    hole: tuple[Card, Card]
    board: list[Card]
    street: str  # PREFLOP / FLOP / TURN / RIVER
    pot: int  # total chips in the middle before this decision
    to_call: int
    stack: int  # chips behind, not counting what's already committed this street
    min_raise_to: int | None
    max_raise_to: int | None
    legal_actions: frozenset[Action]
    button_seat: int
    n_players: int
    live_seats: tuple[int, ...]  # seats still in the hand (not folded), table order


def compute_legal_actions(
    stack: int,
    street_contributed: int,
    current_bet: int,
    min_raise_size: int,
    can_reraise: bool,
) -> LegalActions:
    """`can_reraise` is False when this seat already acted against a short (sub-min) all-in
    raise — that raise doesn't reopen betting for players who already called/checked it.
    """
    to_call = max(0, current_bet - street_contributed)
    actions: set[Action] = set()
    if to_call <= 0:
        actions.add(Action.CHECK)  # folding a free hand isn't a real action — CHECK, not FOLD
    else:
        actions.add(Action.CALL)
        actions.add(Action.FOLD)

    all_in_to = street_contributed + stack
    min_raise_to: int | None = None
    max_raise_to: int | None = None
    if stack > to_call:  # has chips left after matching the call
        if current_bet == 0:
            actions.add(Action.BET)
            min_raise_to = min(min_raise_size, all_in_to)
            max_raise_to = all_in_to
        elif can_reraise:
            actions.add(Action.RAISE)
            min_raise_to = min(current_bet + min_raise_size, all_in_to)
            max_raise_to = all_in_to

    return LegalActions(frozenset(actions), min(to_call, stack), min_raise_to, max_raise_to)


def build_side_pots(contributions: dict[int, int], folded: set[int]) -> list[Pot]:
    """`contributions` is each seat's total chips put in across the whole hand (folded
    seats still fund the pots they contributed to before folding, but can't win them).
    Layers the pot by distinct contribution levels — the classic side-pot algorithm.
    """
    levels = sorted({amt for amt in contributions.values() if amt > 0})
    pots: list[Pot] = []
    prev_level = 0
    for level in levels:
        layer_size = level - prev_level
        contributors = [s for s, amt in contributions.items() if amt >= level]
        amount = layer_size * len(contributors)
        prev_level = level
        if amount <= 0:
            continue
        eligible = frozenset(s for s in contributors if s not in folded)
        if eligible:
            pots.append(Pot(amount, eligible))
        elif pots:
            # every contributor to this layer folded (rare) — fold its chips into the pot below.
            pots[-1] = Pot(pots[-1].amount + amount, pots[-1].eligible_seats)
        else:
            pots.append(Pot(amount, frozenset()))
    return pots


class BettingRound:
    """Drives a single street's betting for a fixed, live-only action-order seat list."""

    def __init__(
        self,
        order: list[int],
        stacks: dict[int, int],
        total_contributed: dict[int, int],
        current_bet: int = 0,
        min_raise_size: int = 1,
        pre_contributed: dict[int, int] | None = None,
        pre_all_in: set[int] | None = None,
    ) -> None:
        self.order = order
        self.stacks = stacks  # mutated in place: chips behind each seat
        self.total_contributed = total_contributed  # mutated in place: whole-hand running total
        self.street_contributed: dict[int, int] = {s: 0 for s in order}
        if pre_contributed:
            for s, amt in pre_contributed.items():
                self.street_contributed[s] = amt
        self.folded: set[int] = set()
        self.all_in: set[int] = set(pre_all_in or ())
        self.current_bet = current_bet
        self.min_raise_size = min_raise_size
        self.acted: set[int] = set()
        self.reopened = True  # whether the most recent aggressive action was a full raise
        self._ptr = 0

    def needs_to_act(self, seat: int) -> bool:
        return (
            seat not in self.folded
            and seat not in self.all_in
            and (self.street_contributed[seat] != self.current_bet or seat not in self.acted)
        )

    def is_complete(self) -> bool:
        return not any(self.needs_to_act(s) for s in self.order)

    def next_seat(self) -> int | None:
        if self.is_complete():
            return None
        n = len(self.order)
        for _ in range(n * 4 + 8):  # generous bound; is_complete() is the real termination check
            seat = self.order[self._ptr % n]
            self._ptr += 1
            if self.needs_to_act(seat):
                return seat
        raise RuntimeError("betting round failed to converge")  # pragma: no cover — defensive

    def legal_actions_for(self, seat: int) -> LegalActions:
        can_reraise = self.reopened or (seat not in self.acted)
        return compute_legal_actions(
            stack=self.stacks[seat],
            street_contributed=self.street_contributed[seat],
            current_bet=self.current_bet,
            min_raise_size=self.min_raise_size,
            can_reraise=can_reraise,
        )

    def apply(self, seat: int, decision: ActionDecision) -> None:
        if decision.action is Action.FOLD:
            self.folded.add(seat)
            return
        if decision.action is Action.CHECK:
            self.acted.add(seat)
            return
        if decision.action is Action.CALL:
            to_call = min(self.current_bet - self.street_contributed[seat], self.stacks[seat])
            self._pay(seat, to_call)
            self.acted.add(seat)
            if self.stacks[seat] == 0:
                self.all_in.add(seat)
            return

        # BET or RAISE
        to_amount = min(decision.to_amount, self.street_contributed[seat] + self.stacks[seat])
        increment = to_amount - self.current_bet
        self._pay(seat, to_amount - self.street_contributed[seat])
        is_full_raise = increment >= self.min_raise_size
        self.current_bet = to_amount
        if is_full_raise:
            self.min_raise_size = increment
            self.reopened = True
            self.acted = {seat}
        else:
            # short all-in raise: doesn't reopen action for seats already in `acted`
            self.reopened = False
            self.acted.add(seat)
        if self.stacks[seat] == 0:
            self.all_in.add(seat)

    def _pay(self, seat: int, amount: int) -> None:
        amount = max(0, amount)
        self.stacks[seat] -= amount
        self.street_contributed[seat] += amount
        self.total_contributed[seat] += amount
