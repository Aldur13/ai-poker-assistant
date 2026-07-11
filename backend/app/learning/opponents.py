"""OpponentProfiler: rolling per-agent VPIP / PFR / aggression-factor / fold-to-raise,
updated from each completed HandRecord, with a quadrant style label.

Profiles are keyed by a string identifier (typically the agent's display name, e.g.
"TightPassive") rather than by table seat — seats are just an index into a given sim run's
agents dict and aren't a stable identity across runs or even across seat-rotation within a
run. Callers supply a `seat -> key` map (usually `{seat: agent.name}`); if two seats share a
name their stats are pooled into one profile, which is the intended behavior (it answers
"how does this style of opponent play", not "how does seat 2 specifically play").
"""
from __future__ import annotations

import threading
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterable

if TYPE_CHECKING:
    from ..sim.game import HandRecord

# VPIP below this -> "tight", else "loose". AF below this -> "passive", else "aggressive".
# Standard-ish poker-tracking cutoffs; not empirically tuned for this sim's agent mix.
TIGHT_VPIP_CUTOFF = 0.28
PASSIVE_AF_CUTOFF = 1.0
MIN_HANDS_FOR_LABEL = 20


@dataclass
class OpponentProfile:
    key: str
    hands_played: int = 0
    vpip_hands: int = 0
    pfr_hands: int = 0
    bets_raises: int = 0
    calls: int = 0
    fold_to_raise_opportunities: int = 0
    fold_to_raise_folds: int = 0

    @property
    def vpip(self) -> float:
        return self.vpip_hands / self.hands_played if self.hands_played else 0.0

    @property
    def pfr(self) -> float:
        return self.pfr_hands / self.hands_played if self.hands_played else 0.0

    @property
    def aggression_factor(self) -> float:
        if self.calls:
            return self.bets_raises / self.calls
        return float(self.bets_raises)  # all aggression, no calls -> report raw count

    @property
    def fold_to_raise(self) -> float:
        if not self.fold_to_raise_opportunities:
            return 0.0
        return self.fold_to_raise_folds / self.fold_to_raise_opportunities

    @property
    def style_label(self) -> str:
        if self.hands_played < MIN_HANDS_FOR_LABEL:
            return "Unrated"
        tight = self.vpip < TIGHT_VPIP_CUTOFF
        passive = self.aggression_factor < PASSIVE_AF_CUTOFF
        if tight and passive:
            return "Tight-Passive"
        if tight and not passive:
            return "Tight-Aggressive"
        if not tight and passive:
            return "Loose-Passive"
        return "Loose-Aggressive"


class OpponentProfiler:
    def __init__(self) -> None:
        self._profiles: dict[str, OpponentProfile] = {}
        self._lock = threading.Lock()

    def observe(self, record: "HandRecord", seat_names: dict[int, str] | None = None) -> None:
        names = seat_names or {}

        def key_for(seat: int) -> str:
            return names.get(seat, f"seat{seat}")

        with self._lock:
            vpip_seats: set[int] = set()
            pfr_seats: set[int] = set()
            for d in record.decisions:
                prof = self._profiles.setdefault(key_for(d.seat), OpponentProfile(key_for(d.seat)))
                if d.action in ("BET", "RAISE"):
                    prof.bets_raises += 1
                elif d.action == "CALL":
                    prof.calls += 1
                if d.to_call > 0:
                    prof.fold_to_raise_opportunities += 1
                    if d.action == "FOLD":
                        prof.fold_to_raise_folds += 1
                if d.street == "PREFLOP" and d.action in ("CALL", "BET", "RAISE"):
                    vpip_seats.add(d.seat)
                if d.street == "PREFLOP" and d.action in ("BET", "RAISE"):
                    pfr_seats.add(d.seat)

            for seat in record.hole_cards:
                prof = self._profiles.setdefault(key_for(seat), OpponentProfile(key_for(seat)))
                prof.hands_played += 1
                if seat in vpip_seats:
                    prof.vpip_hands += 1
                if seat in pfr_seats:
                    prof.pfr_hands += 1

    def get(self, key: str) -> OpponentProfile | None:
        with self._lock:
            return self._profiles.get(key)

    def all_profiles(self) -> list[OpponentProfile]:
        with self._lock:
            return list(self._profiles.values())

    def majority_style(self, keys: Iterable[str]) -> str:
        """Modal style label among the given profile keys (used to build a bluff-state's
        "opponent style" dimension from the current hand's live opponents). Ties broken
        alphabetically for determinism. "Unrated" if no profiles match."""
        with self._lock:
            labels = [self._profiles[k].style_label for k in keys if k in self._profiles]
        if not labels:
            return "Unrated"
        counts = Counter(labels)
        top = max(counts.values())
        return sorted(label for label, c in counts.items() if c == top)[0]

    def to_rows(self) -> list[tuple[str, int, int, int, int, int, int, int]]:
        with self._lock:
            return [
                (
                    p.key,
                    p.hands_played,
                    p.vpip_hands,
                    p.pfr_hands,
                    p.bets_raises,
                    p.calls,
                    p.fold_to_raise_opportunities,
                    p.fold_to_raise_folds,
                )
                for p in self._profiles.values()
            ]

    @classmethod
    def from_rows(
        cls, rows: Iterable[tuple[str, int, int, int, int, int, int, int]]
    ) -> "OpponentProfiler":
        profiler = cls()
        for key, hands_played, vpip_hands, pfr_hands, bets_raises, calls, ftr_opp, ftr_fold in rows:
            profiler._profiles[key] = OpponentProfile(
                key=key,
                hands_played=hands_played,
                vpip_hands=vpip_hands,
                pfr_hands=pfr_hands,
                bets_raises=bets_raises,
                calls=calls,
                fold_to_raise_opportunities=ftr_opp,
                fold_to_raise_folds=ftr_fold,
            )
        return profiler
