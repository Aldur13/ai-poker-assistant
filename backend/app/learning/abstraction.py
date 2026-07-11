"""State abstraction for the tabular-RL learning loop (Phase 5, plan section "Learning").

Every decision point is bucketed to a compact state key:

    (street, strength bucket, position class, opponent-count bucket, pot-odds bucket,
     aggression-faced flag)

Bucketing is deliberately cheap and deterministic — no Monte Carlo — so it can run in the
sim hot path (called once per live decision by LearningAgent) as well as offline during
Trainer replay of recorded hands.

Strength bucket is 0..4, ASCENDING with strength (0 = weakest, 4 = strongest) to match the
plan's language for the bluff tagger ("strength bucket <= 1 (low)" means a weak hand).

Preflop: Chen-formula percentile quintile (RangeModel.percentile — lower percentile means a
stronger hand, i.e. it's in a smaller top-X% slice). Quintile boundaries are inclusive top
20/40/60/80/100 percent, mapped so the top quintile (percentile <= 20) is bucket 4:

    bucket = 4 - floor((percentile - epsilon) / 20), clamped to [0, 4]

Postflop: a cheap deterministic strength score combining made-hand class ordinal (0..8, see
engine.evaluator.HAND_CLASS_ORDER) and draw outs (engine.draws, flop/turn only — outs are 0
on the river since there's no card left to come):

    combined = made_ordinal * 6 + min(outs, 15) * 2

then bucketed by fixed thresholds (documented, not percentile-of-the-moment):

    combined >= 30 -> 4 (very strong: two pair+ with a redraw, trips+, or better)
    combined >= 18 -> 3 (strong: top pair + strong draw, straight/flush made outright)
    combined >= 10 -> 2 (medium: two pair alone, one pair + live draw, big draw with air)
    combined >=  4 -> 1 (weak: bare pair, or a thin draw with no pair)
    else            -> 0 (weakest: no pair, no meaningful draw)

This is a coarse equity proxy, not a substitute for the Monte Carlo equity engine used by
the Assistant — it exists purely to keep self-play training fast.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..engine.cards import Card
from ..engine.draws import detect_draws, total_unique_outs
from ..engine.evaluator import HAND_CLASS_ORDER, evaluate_hand
from ..engine.ranges import RangeModel
from ..sim.betting import ActionView

STREET_BOARD_LEN: dict[str, int] = {"PREFLOP": 0, "FLOP": 3, "TURN": 4, "RIVER": 5}


def preflop_strength_bucket(hole: tuple[Card, Card]) -> int:
    """0 (weakest) .. 4 (strongest) quintile bucket from the Chen-percentile ranking."""
    hand = RangeModel.canonical_hand(hole[0], hole[1])
    pct = RangeModel.percentile(hand)
    quintile = int((pct - 1e-9) // 20)  # 0 = top 20% ... 4 = bottom 20%
    quintile = max(0, min(4, quintile))
    return 4 - quintile


def postflop_strength_bucket(made_ordinal: int, outs: int) -> int:
    """0 (weakest) .. 4 (strongest) bucket from made-hand class + draw outs. See module
    docstring for the exact thresholds."""
    combined = made_ordinal * 6 + min(outs, 15) * 2
    if combined >= 30:
        return 4
    if combined >= 18:
        return 3
    if combined >= 10:
        return 2
    if combined >= 4:
        return 1
    return 0


def strength_bucket(hole: tuple[Card, Card], board: list[Card]) -> int:
    """Dispatches to preflop or postflop bucketing depending on whether a board is dealt."""
    if not board:
        return preflop_strength_bucket(hole)
    made = HAND_CLASS_ORDER[evaluate_hand(list(hole), board).hand_class]
    outs = total_unique_outs(detect_draws(list(hole), board)) if len(board) in (3, 4) else 0
    return postflop_strength_bucket(made, outs)


def position_class(seat: int, button_seat: int, n_players: int) -> str:
    """EARLY / MID / LATE / BLINDS. Assumes contiguous seat ids 0..n_players-1 (true for the
    sim engine — SimRunner/GameEngine always number seats this way).

    Heads-up is a special case: the button posts the small blind and acts first preflop but
    last on every later street, so it's labeled LATE; the other seat (the big blind) is
    labeled BLINDS.

    For 3+ players: seats at offset 1 and 2 after the button (SB, BB) are BLINDS. The
    remaining seats are walked in preflop action order (starting right after the BB, wrapping
    around through the button, which always acts last) and split into EARLY / MID / LATE
    thirds by that order's position, so the button always falls in the LATE third.
    """
    if n_players == 2:
        return "LATE" if seat == button_seat else "BLINDS"

    offset = (seat - button_seat) % n_players
    if offset in (1, 2):
        return "BLINDS"

    non_blind_offsets = list(range(3, n_players)) + [0]  # action order, ends on the button
    count = len(non_blind_offsets)
    idx = non_blind_offsets.index(offset)
    frac = (idx + 1) / count
    if frac <= 1 / 3:
        return "EARLY"
    if frac <= 2 / 3:
        return "MID"
    return "LATE"


def opponent_count_bucket(n_opponents: int) -> str:
    """"1", "2", or "3+" still-live opponents."""
    if n_opponents <= 1:
        return "1"
    if n_opponents == 2:
        return "2"
    return "3+"


def pot_odds_bucket(to_call: int, pot: int) -> str:
    """Discretized to_call/(pot+to_call) ratio. "0" = free to act (no bet facing); otherwise
    L < 20%, M < 35%, H < 50%, X >= 50% (getting worse than 1:1 pot odds)."""
    if to_call <= 0:
        return "0"
    ratio = to_call / (pot + to_call)
    if ratio < 0.20:
        return "L"
    if ratio < 0.35:
        return "M"
    if ratio < 0.50:
        return "H"
    return "X"


@dataclass(frozen=True)
class StateFeatures:
    street: str
    strength: int  # 0..4, ascending
    position: str  # EARLY/MID/LATE/BLINDS
    opponents: str  # "1"/"2"/"3+"
    pot_odds: str  # "0"/"L"/"M"/"H"/"X"
    aggression_faced: bool


def compute_features(view: ActionView) -> StateFeatures:
    n_opponents = len(view.live_seats) - 1
    return StateFeatures(
        street=view.street,
        strength=strength_bucket(view.hole, view.board),
        position=position_class(view.seat, view.button_seat, view.n_players),
        opponents=opponent_count_bucket(n_opponents),
        pot_odds=pot_odds_bucket(view.to_call, view.pot),
        aggression_faced=view.to_call > 0,
    )


def to_key(features: StateFeatures) -> str:
    """Serialize to a compact, human-parseable string used as the PolicyTable/BluffTracker key."""
    agg = "1" if features.aggression_faced else "0"
    return f"{features.street}|S{features.strength}|{features.position}|O{features.opponents}|P{features.pot_odds}|A{agg}"


def compute_state_key(view: ActionView) -> str:
    return to_key(compute_features(view))


_STRENGTH_DESC = {
    0: "air",
    1: "weak pair/thin draw",
    2: "medium (two pair / live draw)",
    3: "strong (top pair+strong draw / made straight-flush)",
    4: "very strong",
}


def describe_state_key(key: str) -> str:
    """Human-readable rendering of a state key, for the learning-stats UI table."""
    fields = key.split("|")
    if len(fields) != 6:
        return key
    street, strength, position, opponents, pot_odds, aggression = fields
    strength_n = int(strength[1:]) if strength.startswith("S") else -1
    strength_desc = _STRENGTH_DESC.get(strength_n, strength)
    opp = opponents[1:] if opponents.startswith("O") else opponents
    po = pot_odds[1:] if pot_odds.startswith("P") else pot_odds
    po_desc = {"0": "no bet facing", "L": "cheap price", "M": "moderate price", "H": "pricey", "X": "steep price"}.get(
        po, po
    )
    agg_desc = "facing aggression" if aggression == "A1" else "no aggression faced"
    return f"{street.title()} · {strength_desc} · {position.title()} position · {opp} opp(s) · {po_desc} · {agg_desc}"
