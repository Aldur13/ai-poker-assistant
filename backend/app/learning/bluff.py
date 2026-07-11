"""BluffTracker: tags and scores bluffing behavior for the learning loop.

A decision is tagged a **bluff** when it's a BET or RAISE taken with a state strength
bucket <= 1 (the bottom two of the five abstraction.py buckets — "air" or a bare
pair/thin draw; see abstraction.py's docstring for the exact thresholds).

**Success definition (documented choice)**: a bluff attempt is scored a success if the
bluffing seat won the hand's pot at all — whether every opponent folded (a "pure" bluff
that worked) or the seat went to showdown and won anyway (a "semi-bluff" that improved or
was live all along). We deliberately don't try to distinguish "won because everyone
folded" from "won because the hand was actually good by the river" — from a strategy
standpoint, a bluff that reaches showdown and wins was still a profitable line to take,
so it counts. This keeps the definition simple and matches how a
human player would review "did my bluff work?".

Bluff-state key: (position class, opponent-count bucket, board texture, opponent-style
majority) — a coarser grouping than the main abstraction state key, since bluff success
depends more on "does this board/position/opponent mix fold" than on hero's exact hand.
"""
from __future__ import annotations

import threading
from collections import Counter
from dataclasses import dataclass
from typing import Iterable

from ..engine.cards import Card

_DEFAULT_ATTEMPTS_PRIOR = 4.0  # pseudo-count for Laplace smoothing toward the prior below
_DEFAULT_SUCCESS_PRIOR = 0.20  # smoothing target for states with little/no data
BLUFF_FREQ_MIN = 0.05
BLUFF_FREQ_MAX = 0.35


def board_texture(board: list[Card]) -> str:
    """Coarse board-texture label: PAIRED > MONOTONE > TWO_TONE > CONNECTED > DRY (first
    match wins, checked in that priority order). "NONE" preflop. This is an approximation
    (e.g. a 4/5-card board with exactly 3 of one suit is bucketed TWO_TONE rather than a
    separate "three-flush" category) — good enough to discriminate bluff spots, not meant
    to be a full texture classifier."""
    if len(board) < 3:
        return "NONE"
    ranks = [c.rank for c in board]
    if len(set(ranks)) < len(ranks):
        return "PAIRED"
    suit_counts = Counter(c.suit for c in board)
    max_suit = max(suit_counts.values())
    if max_suit == len(board):
        return "MONOTONE"
    if max_suit >= 2:
        return "TWO_TONE"
    unique_ranks = sorted(set(ranks))
    if unique_ranks[-1] - unique_ranks[0] <= 4:
        return "CONNECTED"
    return "DRY"


@dataclass
class BluffStats:
    attempts: int = 0
    successes: int = 0
    chips_won: float = 0.0
    chips_lost: float = 0.0


class BluffTracker:
    def __init__(self) -> None:
        self._table: dict[str, BluffStats] = {}
        self._lock = threading.Lock()

    @staticmethod
    def bluff_state_key(position: str, opponents: str, texture: str, opp_style: str) -> str:
        return f"{position}|O{opponents}|{texture}|{opp_style}"

    def record(self, state_key: str, success: bool, chip_return: float) -> None:
        with self._lock:
            st = self._table.setdefault(state_key, BluffStats())
            st.attempts += 1
            if success:
                st.successes += 1
                st.chips_won += max(chip_return, 0.0)
            else:
                st.chips_lost += max(-chip_return, 0.0)

    def bluff_frequency(self, state_key: str) -> float:
        """Smoothed historical success rate for this bluff-state, clamped to
        [BLUFF_FREQ_MIN, BLUFF_FREQ_MAX]. Laplace-smoothed toward a 20% prior with a
        pseudo-count of 4 attempts, so a handful of unlucky/lucky early samples don't send
        the frequency straight to the clamp rails."""
        with self._lock:
            st = self._table.get(state_key)
        if st is None or st.attempts == 0:
            return _DEFAULT_SUCCESS_PRIOR
        smoothed = (st.successes + _DEFAULT_SUCCESS_PRIOR * _DEFAULT_ATTEMPTS_PRIOR) / (
            st.attempts + _DEFAULT_ATTEMPTS_PRIOR
        )
        return max(BLUFF_FREQ_MIN, min(BLUFF_FREQ_MAX, smoothed))

    def overall_success_rate(self) -> float:
        with self._lock:
            total_attempts = sum(s.attempts for s in self._table.values())
            total_successes = sum(s.successes for s in self._table.values())
        return total_successes / total_attempts if total_attempts else 0.0

    def to_rows(self) -> list[tuple[str, int, int, float, float]]:
        with self._lock:
            return [
                (sk, s.attempts, s.successes, s.chips_won, s.chips_lost)
                for sk, s in self._table.items()
            ]

    @classmethod
    def from_rows(cls, rows: Iterable[tuple[str, int, int, float, float]]) -> "BluffTracker":
        tracker = cls()
        for state_key, attempts, successes, chips_won, chips_lost in rows:
            tracker._table[state_key] = BluffStats(attempts, successes, chips_won, chips_lost)
        return tracker
