"""Full NLHE hand: post blinds, deal from a real shuffled Deck, run 4 betting streets with
proper action order, showdown via the Phase-1 evaluator, award side pots. Chip conservation
(sum of stacks + awarded == constant) is asserted after every hand — the classic
correctness trap for a home-grown game engine.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from ..engine.cards import Card
from ..engine.deck import Deck
from ..engine.evaluator import evaluate_hand
from .agents import Agent
from .betting import Action, ActionDecision, ActionView, BettingRound, LegalActions, Pot, build_side_pots

STREETS: tuple[str, ...] = ("PREFLOP", "FLOP", "TURN", "RIVER")


@dataclass(frozen=True)
class DecisionLogEntry:
    seat: int
    street: str
    action: str
    amount: int  # chips this action put into the pot (0 for FOLD/CHECK)
    pot_before: int  # total pot size before this decision
    to_call: int
    equity_snapshot: float | None = None  # seam for Phase 5; not computed in the hot path


@dataclass
class HandRecord:
    hand_number: int
    button_seat: int
    starting_stacks: dict[int, int]
    hole_cards: dict[int, tuple[Card, Card]]
    board: list[Card]
    decisions: list[DecisionLogEntry] = field(default_factory=list)
    pots: list[Pot] = field(default_factory=list)
    winners: dict[int, int] = field(default_factory=dict)  # seat -> chips won this hand
    final_stacks: dict[int, int] = field(default_factory=dict)
    net_chips: dict[int, int] = field(default_factory=dict)


def _active_order_from(all_seats: list[int], pivot_seat: int, live: set[int]) -> list[int]:
    """Table-order seats, live only, starting immediately after `pivot_seat` (which need
    not itself be live). Used for both blind assignment and street action order."""
    n = len(all_seats)
    start_idx = all_seats.index(pivot_seat)
    ordered = [all_seats[(start_idx + 1 + i) % n] for i in range(n)]
    return [s for s in ordered if s in live]


def _sanitize(decision: ActionDecision, legal: LegalActions) -> ActionDecision:
    """Defensively coerce a possibly-illegal agent decision into a legal one."""
    if decision.action not in legal.actions:
        if Action.CHECK in legal.actions:
            return ActionDecision(Action.CHECK)
        if Action.CALL in legal.actions:
            return ActionDecision(Action.CALL)
        return ActionDecision(Action.FOLD)
    if decision.action in (Action.BET, Action.RAISE):
        lo = legal.min_raise_to if legal.min_raise_to is not None else 0
        hi = legal.max_raise_to if legal.max_raise_to is not None else lo
        amt = decision.to_amount
        amt = lo if amt < lo else (hi if amt > hi else amt)
        return ActionDecision(decision.action, amt)
    return decision


class GameEngine:
    def __init__(self, small_blind: int = 1, big_blind: int = 2, rng: random.Random | None = None) -> None:
        self.sb = small_blind
        self.bb = big_blind
        self.rng = rng or random.Random()

    def play_hand(
        self,
        hand_number: int,
        agents: dict[int, Agent],
        stacks: dict[int, int],
        button_seat: int,
    ) -> HandRecord:
        """`stacks` is treated as read-only starting stacks for this hand (every seat must
        have stack > 0 — the caller/runner is responsible for rebuying busted seats)."""
        all_seats = sorted(stacks.keys())
        n = len(all_seats)
        if n < 2:
            raise ValueError("need at least 2 players")
        starting_stacks = dict(stacks)
        live_stacks = dict(stacks)  # chips behind, mutated as the hand proceeds
        folded: set[int] = set()
        hand_all_in: set[int] = set()
        total_contributed: dict[int, int] = {s: 0 for s in all_seats}
        decisions: list[DecisionLogEntry] = []
        deck = Deck()

        if n == 2:
            sb_seat = button_seat
            bb_seat = next(s for s in all_seats if s != button_seat)
        else:
            order_from_btn = _active_order_from(all_seats, button_seat, set(all_seats))
            sb_seat, bb_seat = order_from_btn[0], order_from_btn[1]

        sb_amt = min(self.sb, live_stacks[sb_seat])
        bb_amt = min(self.bb, live_stacks[bb_seat])
        live_stacks[sb_seat] -= sb_amt
        total_contributed[sb_seat] += sb_amt
        live_stacks[bb_seat] -= bb_amt
        total_contributed[bb_seat] += bb_amt
        if live_stacks[sb_seat] == 0:
            hand_all_in.add(sb_seat)
        if live_stacks[bb_seat] == 0:
            hand_all_in.add(bb_seat)

        hole_cards: dict[int, tuple[Card, Card]] = {s: tuple(deck.deal(2, self.rng)) for s in all_seats}
        board: list[Card] = []

        for street in STREETS:
            live = set(all_seats) - folded
            if len(live) <= 1:
                break

            if street == "PREFLOP":
                board_deal = 0
            elif street == "FLOP":
                board_deal = 3
            else:
                board_deal = 1
            if board_deal:
                board.extend(deck.deal(board_deal, self.rng))

            can_act = live - hand_all_in
            if len(can_act) <= 1:
                continue  # everyone but (at most) one is all-in — run the board out, no betting

            if street == "PREFLOP":
                pivot = bb_seat
                current_bet = bb_amt
                min_raise_size = self.bb
                pre_contributed = {sb_seat: sb_amt, bb_seat: bb_amt}
                pre_all_in = {s for s in (sb_seat, bb_seat) if s in hand_all_in}
            else:
                pivot = button_seat
                current_bet = 0
                min_raise_size = self.bb
                pre_contributed = None
                pre_all_in = {s for s in live if s in hand_all_in}

            order = _active_order_from(all_seats, pivot, live)
            round_ = BettingRound(
                order=order,
                stacks=live_stacks,
                total_contributed=total_contributed,
                current_bet=current_bet,
                min_raise_size=min_raise_size,
                pre_contributed=pre_contributed,
                pre_all_in=pre_all_in,
            )

            while True:
                seat = round_.next_seat()
                if seat is None:
                    break
                legal = round_.legal_actions_for(seat)
                pot_before = sum(total_contributed.values())
                view = ActionView(
                    seat=seat,
                    hole=hole_cards[seat],
                    board=list(board),
                    street=street,
                    pot=pot_before,
                    to_call=legal.call_amount,
                    stack=live_stacks[seat],
                    min_raise_to=legal.min_raise_to,
                    max_raise_to=legal.max_raise_to,
                    legal_actions=legal.actions,
                    button_seat=button_seat,
                    n_players=n,
                    live_seats=tuple(sorted(live)),
                )
                decision = _sanitize(agents[seat].act(view, self.rng), legal)
                contributed_before = round_.total_contributed[seat]
                round_.apply(seat, decision)
                paid = round_.total_contributed[seat] - contributed_before
                decisions.append(
                    DecisionLogEntry(
                        seat=seat,
                        street=street,
                        action=decision.action.value,
                        amount=paid,
                        pot_before=pot_before,
                        to_call=legal.call_amount,
                    )
                )
                if seat in round_.folded:
                    folded.add(seat)
                if seat in round_.all_in:
                    hand_all_in.add(seat)
                if len(set(all_seats) - folded) <= 1:
                    break  # everyone else folded — hand is over, don't ask the last player to act

        live_final = set(all_seats) - folded
        winners: dict[int, int] = {}
        pots: list[Pot] = []
        if len(live_final) == 1:
            winner = next(iter(live_final))
            amount = sum(total_contributed.values())
            winners[winner] = amount
            live_stacks[winner] += amount
        else:
            pots = build_side_pots(total_contributed, folded)
            odd_chip_order = _active_order_from(all_seats, button_seat, set(all_seats))
            for pot in pots:
                if not pot.eligible_seats:
                    continue  # degenerate: nobody eligible (shouldn't happen with >=2 live players)
                results = {s: evaluate_hand(list(hole_cards[s]), board) for s in pot.eligible_seats}
                best = max(results.values())
                pot_winners = [s for s, r in results.items() if r == best]
                pot_winners_ordered = [s for s in odd_chip_order if s in pot_winners]
                base = pot.amount // len(pot_winners_ordered)
                remainder = pot.amount - base * len(pot_winners_ordered)
                for i, s in enumerate(pot_winners_ordered):
                    share = base + (1 if i < remainder else 0)
                    winners[s] = winners.get(s, 0) + share
                    live_stacks[s] += share

        final_stacks = dict(live_stacks)
        net_chips = {s: final_stacks[s] - starting_stacks[s] for s in all_seats}

        assert sum(final_stacks.values()) == sum(starting_stacks.values()), (
            f"chip conservation violated: {sum(final_stacks.values())} != {sum(starting_stacks.values())}"
        )

        return HandRecord(
            hand_number=hand_number,
            button_seat=button_seat,
            starting_stacks=starting_stacks,
            hole_cards=hole_cards,
            board=board,
            decisions=decisions,
            pots=pots,
            winners=winners,
            final_stacks=final_stacks,
            net_chips=net_chips,
        )
