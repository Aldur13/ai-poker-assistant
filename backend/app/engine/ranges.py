"""Preflop range model over the 169 canonical starting hands.

Hands are ranked by the Bill Chen starting-hand formula (a well-known, publicly
documented scoring heuristic) rather than an embedded literal ranking table.
"""
from __future__ import annotations

import math
import random
from itertools import combinations
from typing import Iterable

from .cards import Card, INT_TO_RANK, RANK_TO_INT, SUIT_CHARS

RANKS_HIGH_TO_LOW = "AKQJT98765432"


def _rank_val(c: str) -> int:
    return RANK_TO_INT[c]


def _high_card_points(rank_char: str) -> float:
    if rank_char == "A":
        return 10.0
    if rank_char == "K":
        return 8.0
    if rank_char == "Q":
        return 7.0
    if rank_char == "J":
        return 6.0
    if rank_char == "T":
        return 5.0
    return _rank_val(rank_char) / 2.0


def _chen_score(hi: str, lo: str, suited: bool) -> float:
    if hi == lo:
        pts = max(_high_card_points(hi) * 2, 5.0)
    else:
        pts = _high_card_points(hi)
        if suited:
            pts += 2.0
        gap = _rank_val(hi) - _rank_val(lo) - 1
        gap_penalty = {0: 0, 1: 1, 2: 2, 3: 4}.get(gap, 5)
        pts -= gap_penalty
        if gap <= 1 and _rank_val(hi) < _rank_val("Q"):
            pts += 1.0
    return math.ceil(pts * 2) / 2.0  # round up to nearest 0.5


def _canonical_hands() -> list[str]:
    hands = []
    for i, hi in enumerate(RANKS_HIGH_TO_LOW):
        for lo in RANKS_HIGH_TO_LOW[i:]:
            if hi == lo:
                hands.append(hi + lo)
            else:
                hands.append(hi + lo + "s")
                hands.append(hi + lo + "o")
    return hands


def _is_suited(hand: str) -> bool:
    return len(hand) == 3 and hand[2] == "s"


_HAND_SCORES = {h: _chen_score(h[0], h[1], _is_suited(h)) for h in _canonical_hands()}
_RANKED_HANDS = sorted(_HAND_SCORES, key=lambda h: (-_HAND_SCORES[h], h))


class RangeModel:
    """169 canonical starting hands ranked best-to-worst by Chen-formula strength."""

    ALL_HANDS: tuple[str, ...] = tuple(_RANKED_HANDS)

    @classmethod
    def top_percent(cls, pct: float) -> set[str]:
        if not (0 < pct <= 100):
            raise ValueError("pct must be in (0, 100]")
        n = max(1, round(len(cls.ALL_HANDS) * pct / 100))
        return set(cls.ALL_HANDS[:n])

    @staticmethod
    def combos_for_hand(hand: str) -> list[tuple[Card, Card]]:
        """All concrete card-pair combos for a canonical hand string, e.g. 'AKs', 'AKo', 'AA'."""
        hi, lo = hand[0], hand[1]
        combos: list[tuple[Card, Card]] = []
        if hi == lo:
            for s1, s2 in combinations(SUIT_CHARS, 2):
                combos.append((Card(_rank_val(hi), s1), Card(_rank_val(lo), s2)))
        elif _is_suited(hand):
            for s in SUIT_CHARS:
                combos.append((Card(_rank_val(hi), s), Card(_rank_val(lo), s)))
        else:
            for s1 in SUIT_CHARS:
                for s2 in SUIT_CHARS:
                    if s1 != s2:
                        combos.append((Card(_rank_val(hi), s1), Card(_rank_val(lo), s2)))
        return combos

    @classmethod
    def canonical_hand(cls, c1: Card, c2: Card) -> str:
        """Convert two concrete hole cards to their canonical hand string, e.g. 'AKs', 'AKo', 'AA'."""
        hi, lo = (c1, c2) if c1.rank >= c2.rank else (c2, c1)
        hi_char, lo_char = INT_TO_RANK[hi.rank], INT_TO_RANK[lo.rank]
        if hi.rank == lo.rank:
            return hi_char + lo_char
        return hi_char + lo_char + ("s" if hi.suit == lo.suit else "o")

    @classmethod
    def percentile(cls, hand: str) -> float:
        """Smallest top-X% bucket containing this hand, e.g. AA -> ~0.6, 72o -> 100."""
        idx = cls.ALL_HANDS.index(hand)
        return (idx + 1) / len(cls.ALL_HANDS) * 100

    @classmethod
    def sample(
        cls, hands: Iterable[str], remaining: frozenset[Card], rng: random.Random
    ) -> tuple[Card, Card] | None:
        """Draw a concrete 2-card combo uniformly from all valid combos of `hands` in `remaining`."""
        valid: list[tuple[Card, Card]] = []
        for h in hands:
            for c1, c2 in cls.combos_for_hand(h):
                if c1 in remaining and c2 in remaining:
                    valid.append((c1, c2))
        if not valid:
            return None
        return rng.choice(valid)
