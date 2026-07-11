"""Thin wrapper over treys.Evaluator. Callers never touch treys directly."""
from __future__ import annotations

from dataclasses import dataclass
from functools import total_ordering

from treys import Evaluator as _TreysEvaluator

from .cards import Card

_evaluator = _TreysEvaluator()

# treys hand_class strings, ordinal-ranked worst (0) to best (8). Shared by agents.py
# (heuristic gating) and learning/abstraction.py (postflop strength bucketing).
HAND_CLASS_ORDER: dict[str, int] = {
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


@total_ordering
@dataclass(frozen=True)
class HandResult:
    """rank: treys hand-rank int, LOWER is better (1 = royal flush, 7462 = worst high card)."""

    rank: int
    hand_class: str

    @property
    def score(self) -> int:
        """Higher is better; use when you want conventional max()-is-best ordering."""
        return -self.rank

    def beats(self, other: "HandResult") -> bool:
        return self.rank < other.rank

    def ties(self, other: "HandResult") -> bool:
        return self.rank == other.rank

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, HandResult):
            return NotImplemented
        return self.rank == other.rank

    def __lt__(self, other: "HandResult") -> bool:
        if not isinstance(other, HandResult):
            return NotImplemented
        # "less than" means weaker hand, i.e. higher treys rank
        return self.rank > other.rank


def evaluate_hand(hole: list[Card], board: list[Card]) -> HandResult:
    """Evaluate the best 5-card hand from hole+board. Total cards must be 5, 6, or 7."""
    total = len(hole) + len(board)
    if total not in (5, 6, 7):
        raise ValueError(f"evaluator supports 5, 6, or 7 total cards, got {total}")
    hole_ints = [c.to_treys() for c in hole]
    board_ints = [c.to_treys() for c in board]
    rank = _evaluator.evaluate(hole_ints, board_ints)
    hand_class = _evaluator.class_to_string(_evaluator.get_rank_class(rank))
    return HandResult(rank=rank, hand_class=hand_class)


def best_of(results: list[HandResult]) -> HandResult:
    """Return the strongest HandResult (max() works too since __lt__ is defined for strength)."""
    return max(results)
