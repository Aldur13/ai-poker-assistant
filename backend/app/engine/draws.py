"""Draw/outs detection on the flop or turn, with exact-combinatorics improvement odds."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .cards import Card, RANK_TO_INT, SUIT_CHARS

ACE = 14


@dataclass(frozen=True)
class Draw:
    name: str
    outs: int
    improve_probability: float
    out_cards: frozenset[Card]


def _unseen_count(hole: list[Card], board: list[Card]) -> int:
    return 52 - len(hole) - len(board)


def _improve_probability(outs: int, unseen: int, cards_to_come: int) -> float:
    if outs <= 0 or unseen <= 0:
        return 0.0
    if cards_to_come == 1:
        return outs / unseen
    if cards_to_come == 2:
        miss = math.comb(unseen - outs, 2) / math.comb(unseen, 2)
        return 1 - miss
    raise ValueError("cards_to_come must be 1 or 2")


def detect_draws(hole: list[Card], board: list[Card]) -> list[Draw]:
    if len(hole) != 2:
        raise ValueError("hole must have exactly 2 cards")
    if len(board) not in (3, 4):
        raise ValueError("draws are only defined on the flop (3) or turn (4)")

    seen = list(hole) + list(board)
    seen_set = set(seen)
    unseen = _unseen_count(hole, board)
    cards_to_come = 2 if len(board) == 3 else 1

    draws: list[Draw] = []

    # --- flush draw: 4 to a suit, with hero holding at least one of that suit ---
    suit_counts = {s: 0 for s in SUIT_CHARS}
    for c in seen:
        suit_counts[c.suit] += 1
    hero_suits = {c.suit for c in hole}
    for suit, count in suit_counts.items():
        if count == 4 and suit in hero_suits:
            out_cards = frozenset(
                Card(r, suit) for r in RANK_TO_INT.values() if Card(r, suit) not in seen_set
            )
            draws.append(
                Draw(
                    "Flush Draw",
                    len(out_cards),
                    _improve_probability(len(out_cards), unseen, cards_to_come),
                    out_cards,
                )
            )

    # --- straight draws: OESD / gutshot via 5-consecutive-rank windows (ace-low included) ---
    present_ranks = {c.rank for c in seen}
    if ACE in present_ranks:
        present_ranks = present_ranks | {1}

    missing_ranks: set[int] = set()
    for start in range(1, 11):  # windows [1..5] through [10..14]
        window = set(range(start, start + 5))
        present_in_window = window & present_ranks
        if len(present_in_window) == 4:
            missing = window - present_in_window
            if len(missing) == 1:
                missing_ranks |= missing

    if missing_ranks:
        straight_out_cards: set[Card] = set()
        for rank in missing_ranks:
            actual_rank = ACE if rank == 1 else rank
            for s in SUIT_CHARS:
                card = Card(actual_rank, s)
                if card not in seen_set:
                    straight_out_cards.add(card)
        frozen_straight_outs = frozenset(straight_out_cards)
        name = "Open-Ended Straight Draw" if len(missing_ranks) >= 2 else "Gutshot Straight Draw"
        draws.append(
            Draw(
                name,
                len(frozen_straight_outs),
                _improve_probability(len(frozen_straight_outs), unseen, cards_to_come),
                frozen_straight_outs,
            )
        )

    # --- overcards: hero hole card ranked above every board card ---
    board_max_rank = max(c.rank for c in board)
    for c in hole:
        if c.rank > board_max_rank:
            out_cards = frozenset(
                Card(c.rank, s) for s in SUIT_CHARS if Card(c.rank, s) not in seen_set
            )
            draws.append(
                Draw(
                    f"Overcard ({c})",
                    len(out_cards),
                    _improve_probability(len(out_cards), unseen, cards_to_come),
                    out_cards,
                )
            )

    # --- pocket pair -> set ---
    if hole[0].rank == hole[1].rank:
        rank = hole[0].rank
        board_ranks = {c.rank for c in board}
        if rank not in board_ranks:  # not already trips/quads on board
            out_cards = frozenset(
                Card(rank, s) for s in SUIT_CHARS if Card(rank, s) not in seen_set
            )
            draws.append(
                Draw(
                    "Set Draw",
                    len(out_cards),
                    _improve_probability(len(out_cards), unseen, cards_to_come),
                    out_cards,
                )
            )

    return draws


def total_unique_outs(draws: list[Draw]) -> int:
    """Union of out cards across draws — a card completing two draws at once is not double-counted."""
    union: set[Card] = set()
    for d in draws:
        union |= d.out_cards
    return len(union)
