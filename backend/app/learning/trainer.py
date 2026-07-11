"""Trainer: turns a completed HandRecord into PolicyTable / BluffTracker / OpponentProfiler
updates. Runs after each hand (called from SimRunner when learning is enabled), off the
per-decision hot path.

For every recorded decision it reconstructs the ActionView the acting agent would have
seen (hole cards + board-at-that-point + pot/to_call are all already in HandRecord/
DecisionLogEntry; nothing needed to be added there), derives the abstraction state key,
and assigns the seat's terminal whole-hand net chip result as a Monte Carlo return to that
decision. Every decision by a seat in a hand gets the SAME return (the hand's final net
chips for that seat) — plain every-visit Monte Carlo control, no bootstrapping/TD.

`replay_decisions()` is factored out so db/repo.py can reuse the exact same
reconstruction (for accurate `state_key`/`was_bluff` columns on the persisted `decisions`
table) without duplicating the street/live-seats bookkeeping.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..sim.betting import Action, ActionView
from .abstraction import STREET_BOARD_LEN, StateFeatures, compute_features, to_key
from .bluff import BluffTracker, board_texture
from .opponents import OpponentProfiler
from .policy import PolicyTable

if TYPE_CHECKING:
    from ..sim.game import DecisionLogEntry, HandRecord

_BLUFF_ACTIONS = (Action.BET.value, Action.RAISE.value)
BLUFF_STRENGTH_CUTOFF = 1  # strength bucket <= this is tagged a bluff on a bet/raise


@dataclass(frozen=True)
class DecisionFeatures:
    entry: "DecisionLogEntry"
    features: StateFeatures
    state_key: str
    is_bluff: bool
    opponents_at_decision: tuple[int, ...]  # live seats (excluding the actor) when this decision was made


def replay_decisions(record: "HandRecord") -> list[DecisionFeatures]:
    """Walk a HandRecord's decisions in order, reconstructing each one's abstraction state
    key. Reproduces GameEngine.play_hand's exact live-seats semantics: `live` is snapshotted
    once per street (folds from earlier streets only) and held constant through the street
    even as players fold mid-street, since that's what the acting agent actually saw."""
    all_seats = sorted(record.starting_stacks.keys())
    n_players = len(all_seats)

    folded: set[int] = set()
    current_street: str | None = None
    street_live: tuple[int, ...] = tuple(all_seats)
    out: list[DecisionFeatures] = []

    for d in record.decisions:
        if d.street != current_street:
            current_street = d.street
            street_live = tuple(sorted(set(all_seats) - folded))

        board_at_decision = record.board[: STREET_BOARD_LEN[d.street]]
        view = ActionView(
            seat=d.seat,
            hole=record.hole_cards[d.seat],
            board=board_at_decision,
            street=d.street,
            pot=d.pot_before,
            to_call=d.to_call,
            stack=0,
            min_raise_to=None,
            max_raise_to=None,
            legal_actions=frozenset(),
            button_seat=record.button_seat,
            n_players=n_players,
            live_seats=street_live,
        )
        features = compute_features(view)
        state_key = to_key(features)
        is_bluff = d.action in _BLUFF_ACTIONS and features.strength <= BLUFF_STRENGTH_CUTOFF
        opponents = tuple(s for s in street_live if s != d.seat)
        out.append(DecisionFeatures(d, features, state_key, is_bluff, opponents))

        if d.action == "FOLD":
            folded.add(d.seat)

    return out


class Trainer:
    def __init__(
        self,
        policy: PolicyTable | None = None,
        bluff: BluffTracker | None = None,
        profiler: OpponentProfiler | None = None,
    ) -> None:
        self.policy = policy if policy is not None else PolicyTable()
        self.bluff = bluff if bluff is not None else BluffTracker()
        self.profiler = profiler if profiler is not None else OpponentProfiler()
        self.hands_observed = 0

    def observe(self, record: "HandRecord", seat_names: dict[int, str] | None = None) -> None:
        """`seat_names` maps seat -> agent display name, used for both the bluff tracker's
        opponent-style-majority dimension and the persisted opponent profile keys; defaults
        to a synthetic "seatN" identity per seat if omitted."""
        names = seat_names or {}

        for df in replay_decisions(record):
            d, features = df.entry, df.features
            chip_return = float(record.net_chips.get(d.seat, 0))
            self.policy.update(df.state_key, d.action, chip_return)

            if df.is_bluff:
                # Opponent style is looked up against the profiler's state BEFORE this
                # hand's own observe() call below, so a bluff's context reflects opponents'
                # style as known prior to this hand (no leakage of this hand's own outcome
                # into its own bluff-context label).
                opp_keys = [names.get(s, f"seat{s}") for s in df.opponents_at_decision]
                opp_style = self.profiler.majority_style(opp_keys)
                board_at_decision = record.board[: STREET_BOARD_LEN[d.street]]
                texture = board_texture(board_at_decision)
                bluff_key = BluffTracker.bluff_state_key(
                    features.position, features.opponents, texture, opp_style
                )
                success = d.seat in record.winners
                self.bluff.record(bluff_key, success, chip_return)

        self.profiler.observe(record, names)
        self.hands_observed += 1
