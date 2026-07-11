"""SimRunner: drives N-agent self-play across many hands headlessly, aggregating
per-agent stats and reporting progress via callback. Busted seats rebuy between hands
so a run can go indefinitely. Thread-safe snapshot() lets an API/WS layer poll state
from a different thread than the one running the hand loop.

`hand_sink` (optional) is called with every completed HandRecord — the hook
routes_simulate.py uses to feed Trainer.observe() + batched SQLite persistence when
`learning_enabled` is set, without SimRunner itself needing to know about learning/DB.
"""
from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass, field
from typing import Callable

from .agents import Agent
from .game import GameEngine, HandRecord

DEFAULT_STARTING_STACK = 200


@dataclass
class AgentStats:
    seat: int
    name: str
    hands_played: int = 0
    hands_won: int = 0
    net_chips: int = 0
    vpip_hands: int = 0  # hands where this seat voluntarily called/bet/raised preflop


@dataclass
class SimStats:
    hands_played: int = 0
    hands_per_sec: float = 0.0
    agents: dict[int, AgentStats] = field(default_factory=dict)
    recent_hands: list[HandRecord] = field(default_factory=list)


class SimRunner:
    def __init__(
        self,
        agents: dict[int, Agent],
        starting_stack: int = DEFAULT_STARTING_STACK,
        small_blind: int = 1,
        big_blind: int = 2,
        seed: int | None = None,
        recent_hands_capacity: int = 5,
        hand_sink: Callable[[HandRecord], None] | None = None,
    ) -> None:
        if len(agents) < 2:
            raise ValueError("need at least 2 agents")
        self.agents = agents
        self.n_players = len(agents)
        self.starting_stack = starting_stack
        self.rng = random.Random(seed)
        self.engine = GameEngine(small_blind, big_blind, self.rng)
        self.stacks: dict[int, int] = {s: starting_stack for s in agents}
        self.button_seat = 0
        self.stats = SimStats(agents={s: AgentStats(s, a.name) for s, a in agents.items()})
        self._recent_capacity = recent_hands_capacity
        self.hand_sink = hand_sink
        self._stop = False
        self._pause = False
        self._hand_count = 0
        self._lock = threading.Lock()

    @property
    def stop_requested(self) -> bool:
        return self._stop

    def stop(self) -> None:
        self._stop = True

    def pause(self) -> None:
        self._pause = True

    def resume(self) -> None:
        self._pause = False

    def run(
        self,
        n_hands: int,
        progress_every: int = 100,
        on_progress: Callable[[SimStats], None] | None = None,
    ) -> SimStats:
        start = time.monotonic()
        for _ in range(n_hands):
            if self._stop:
                break
            while self._pause and not self._stop:
                time.sleep(0.05)
            if self._stop:
                break

            self._rebuy_busted()
            record = self.engine.play_hand(self._hand_count, self.agents, dict(self.stacks), self.button_seat)
            self.stacks = dict(record.final_stacks)
            self._hand_count += 1
            self.button_seat = (self.button_seat + 1) % self.n_players
            self._ingest(record)
            if self.hand_sink is not None:
                self.hand_sink(record)

            if self._hand_count % progress_every == 0:
                elapsed = time.monotonic() - start
                with self._lock:
                    self.stats.hands_per_sec = self._hand_count / elapsed if elapsed > 0 else 0.0
                if on_progress:
                    on_progress(self.stats)

        elapsed = time.monotonic() - start
        with self._lock:
            self.stats.hands_per_sec = self._hand_count / elapsed if elapsed > 0 else 0.0
        return self.stats

    def _rebuy_busted(self) -> None:
        for s in self.stacks:
            if self.stacks[s] <= 0:
                self.stacks[s] = self.starting_stack

    def _ingest(self, record: HandRecord) -> None:
        with self._lock:
            self.stats.hands_played += 1
            for seat, delta in record.net_chips.items():
                st = self.stats.agents[seat]
                st.hands_played += 1
                st.net_chips += delta
                if seat in record.winners:
                    st.hands_won += 1
                if any(
                    d.seat == seat and d.street == "PREFLOP" and d.action in ("CALL", "BET", "RAISE")
                    for d in record.decisions
                ):
                    st.vpip_hands += 1
            self.stats.recent_hands.append(record)
            if len(self.stats.recent_hands) > self._recent_capacity:
                self.stats.recent_hands.pop(0)

    def snapshot(self) -> dict:
        """JSON-serializable summary for the API/WS layer."""
        with self._lock:
            agents = [
                {
                    "seat": st.seat,
                    "name": st.name,
                    "hands_played": st.hands_played,
                    "hands_won": st.hands_won,
                    "net_chips": st.net_chips,
                    "win_rate": (st.hands_won / st.hands_played) if st.hands_played else 0.0,
                    "vpip": (st.vpip_hands / st.hands_played) if st.hands_played else 0.0,
                }
                for st in self.stats.agents.values()
            ]
            recent_hands = [
                {
                    "hand_number": r.hand_number,
                    "board": [str(c) for c in r.board],
                    "pot": sum(r.winners.values()),
                    "winners": {str(s): amt for s, amt in r.winners.items()},
                }
                for r in self.stats.recent_hands[-self._recent_capacity :]
            ]
            return {
                "hands_played": self.stats.hands_played,
                "hands_per_sec": self.stats.hands_per_sec,
                "agents": agents,
                "recent_hands": recent_hands,
            }
