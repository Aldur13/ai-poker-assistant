"""PolicyTable: the tabular-RL learning table. Maps (state_key, action) -> visit
count / total return / average chip return, accumulated from Monte Carlo (whole-hand)
returns. `choose()` implements a softmax over avg-return with an explicit exploration
floor mixed in via epsilon (regret-matching flavored, per the plan) — this is the only
place action-selection probability is computed, so both LearningAgent (live) and any
stats/explain code (offline) see the same distribution.

Thread-safety: one lock guards the whole table. The sim runs a single writer thread
(Trainer.observe after each hand); readers (stats API, or a second LearningAgent seat in
the same run calling `choose`) may run concurrently from other threads. A single lock is
plenty for this workload — it's held only for dict lookups/updates, never across I/O.
"""
from __future__ import annotations

import math
import random
import threading
from dataclasses import dataclass
from typing import Iterable


@dataclass
class PolicyEntry:
    visits: int = 0
    total_return: float = 0.0
    avg_return: float = 0.0


class PolicyTable:
    def __init__(self, temperature: float = 8.0) -> None:
        """`temperature` scales the softmax (in chip units) — larger means flatter/more
        exploratory action probabilities for a given spread of avg returns; 8 chips is
        ~4 big blinds at the sim's default 1/2 blinds, a reasonable "this matters but
        isn't everything" scale."""
        if temperature <= 0:
            raise ValueError("temperature must be positive")
        self.temperature = temperature
        self._table: dict[str, dict[str, PolicyEntry]] = {}
        self._lock = threading.Lock()

    def has_state(self, state_key: str) -> bool:
        with self._lock:
            bucket = self._table.get(state_key)
            return bool(bucket) and any(e.visits > 0 for e in bucket.values())

    @property
    def states_learned(self) -> int:
        with self._lock:
            return len(self._table)

    def choose(
        self,
        state_key: str,
        legal_actions: Iterable[str],
        rng: random.Random,
        epsilon: float,
    ) -> str:
        """Softmax over avg_return for each legal action (unvisited actions default to a
        neutral 0.0 prior), then blended with a uniform distribution weighted by `epsilon`
        so every legal action keeps at least `epsilon / len(legal_actions)` probability —
        the "exploration floor". Caller decays epsilon over training; this method is a pure
        function of its inputs plus the current table snapshot."""
        actions = list(legal_actions)
        if not actions:
            raise ValueError("choose() requires at least one legal action")
        if len(actions) == 1:
            return actions[0]

        with self._lock:
            bucket = self._table.get(state_key, {})
            values = [bucket[a].avg_return if a in bucket else 0.0 for a in actions]

        peak = max(values)
        exp_vals = [math.exp((v - peak) / self.temperature) for v in values]
        denom = sum(exp_vals)
        softmax_p = [e / denom for e in exp_vals]

        eps = max(0.0, min(1.0, epsilon))
        uniform_p = 1.0 / len(actions)
        blended = [(1 - eps) * sp + eps * uniform_p for sp in softmax_p]
        total = sum(blended)  # guards float drift; should already be ~1.0
        weights = [b / total for b in blended]

        return rng.choices(actions, weights=weights, k=1)[0]

    def update(self, state_key: str, action: str, chip_return: float) -> None:
        with self._lock:
            bucket = self._table.setdefault(state_key, {})
            entry = bucket.setdefault(action, PolicyEntry())
            entry.visits += 1
            entry.total_return += chip_return
            entry.avg_return = entry.total_return / entry.visits

    def action_values(self, state_key: str) -> dict[str, PolicyEntry]:
        """Snapshot of learned (action -> entry) for a state; empty dict if unvisited."""
        with self._lock:
            bucket = self._table.get(state_key, {})
            return {a: PolicyEntry(e.visits, e.total_return, e.avg_return) for a, e in bucket.items()}

    def top_states(self, n: int = 20) -> list[dict]:
        """States ranked by total visit count, for the learning-stats API/UI table."""
        with self._lock:
            snapshot = [
                (sum(e.visits for e in bucket.values()), sk, dict(bucket))
                for sk, bucket in self._table.items()
            ]
        snapshot.sort(key=lambda t: -t[0])
        return [
            {
                "state_key": sk,
                "total_visits": total_visits,
                "actions": {
                    a: {"visits": e.visits, "avg_return": e.avg_return} for a, e in bucket.items()
                },
            }
            for total_visits, sk, bucket in snapshot[:n]
        ]

    def to_rows(self) -> list[tuple[str, str, int, float, float]]:
        with self._lock:
            return [
                (sk, a, e.visits, e.total_return, e.avg_return)
                for sk, bucket in self._table.items()
                for a, e in bucket.items()
            ]

    @classmethod
    def from_rows(
        cls, rows: Iterable[tuple[str, str, int, float, float]], temperature: float = 8.0
    ) -> "PolicyTable":
        table = cls(temperature=temperature)
        for state_key, action, visits, total_return, avg_return in rows:
            table._table.setdefault(state_key, {})[action] = PolicyEntry(
                visits=visits, total_return=total_return, avg_return=avg_return
            )
        return table
