"""OpponentProfiler: VPIP/PFR/AF/fold-to-raise math on a scripted decision sequence,
quadrant style labeling, and majority-style tie-breaking."""
from __future__ import annotations

from app.engine.cards import Card
from app.learning.opponents import MIN_HANDS_FOR_LABEL, OpponentProfile, OpponentProfiler
from app.sim.game import DecisionLogEntry, HandRecord

_HOLE = (Card.from_str("Ah"), Card.from_str("Kh"))


def _fake_hand(decisions: list[DecisionLogEntry]) -> HandRecord:
    """A HandRecord with just enough populated for OpponentProfiler.observe(), which only
    reads `.decisions` and `.hole_cards`."""
    return HandRecord(
        hand_number=0,
        button_seat=0,
        starting_stacks={0: 200, 1: 200},
        hole_cards={0: _HOLE, 1: _HOLE},
        board=[],
        decisions=decisions,
    )


def test_vpip_pfr_af_fold_to_raise_scripted_sequence():
    # Seat 0: opens (raises preflop with nothing to call, e.g. first-in from the blind),
    # bets the flop, then folds to a river raise it faces.
    # Seat 1: calls preflop and the flop bet, then raises the river.
    decisions = [
        DecisionLogEntry(seat=0, street="PREFLOP", action="RAISE", amount=4, pot_before=3, to_call=0),
        DecisionLogEntry(seat=1, street="PREFLOP", action="CALL", amount=2, pot_before=7, to_call=2),
        DecisionLogEntry(seat=0, street="FLOP", action="BET", amount=6, pot_before=8, to_call=0),
        DecisionLogEntry(seat=1, street="FLOP", action="CALL", amount=6, pot_before=14, to_call=6),
        DecisionLogEntry(seat=1, street="RIVER", action="RAISE", amount=10, pot_before=20, to_call=0),
        DecisionLogEntry(seat=0, street="RIVER", action="FOLD", amount=0, pot_before=30, to_call=10),
    ]
    profiler = OpponentProfiler()
    profiler.observe(_fake_hand(decisions), seat_names={0: "Hero", 1: "Villain"})

    hero = profiler.get("Hero")
    villain = profiler.get("Villain")
    assert hero.hands_played == villain.hands_played == 1
    assert hero.vpip == 1.0  # raised preflop
    assert hero.pfr == 1.0
    assert hero.bets_raises == 2  # preflop RAISE + flop BET
    assert hero.fold_to_raise == 1.0  # its one facing-a-bet spot (the river) it folded

    assert villain.vpip == 1.0  # called preflop
    assert villain.pfr == 0.0  # never raised preflop
    assert villain.calls == 2  # preflop call + flop call
    assert villain.bets_raises == 1  # the river raise
    assert villain.fold_to_raise == 0.0  # it faced one bet (the flop) and called, not folded


def test_style_label_quadrants_from_raw_counts():
    tight_passive = OpponentProfile(
        "A", hands_played=MIN_HANDS_FOR_LABEL, vpip_hands=2, pfr_hands=0, bets_raises=1, calls=10
    )
    tight_aggressive = OpponentProfile(
        "B", hands_played=MIN_HANDS_FOR_LABEL, vpip_hands=2, pfr_hands=2, bets_raises=10, calls=1
    )
    loose_passive = OpponentProfile(
        "C", hands_played=MIN_HANDS_FOR_LABEL, vpip_hands=15, pfr_hands=1, bets_raises=1, calls=10
    )
    loose_aggressive = OpponentProfile(
        "D", hands_played=MIN_HANDS_FOR_LABEL, vpip_hands=15, pfr_hands=12, bets_raises=10, calls=1
    )
    assert tight_passive.style_label == "Tight-Passive"
    assert tight_aggressive.style_label == "Tight-Aggressive"
    assert loose_passive.style_label == "Loose-Passive"
    assert loose_aggressive.style_label == "Loose-Aggressive"


def test_style_label_unrated_below_min_hands():
    prof = OpponentProfile("A", hands_played=MIN_HANDS_FOR_LABEL - 1, vpip_hands=0, calls=1)
    assert prof.style_label == "Unrated"


def test_majority_style_ties_break_alphabetically():
    profiler = OpponentProfiler()
    profiler._profiles["A"] = OpponentProfile(
        "A", hands_played=MIN_HANDS_FOR_LABEL, vpip_hands=2, pfr_hands=2, bets_raises=10, calls=1
    )  # Tight-Aggressive
    profiler._profiles["B"] = OpponentProfile(
        "B", hands_played=MIN_HANDS_FOR_LABEL, vpip_hands=15, pfr_hands=12, bets_raises=10, calls=1
    )  # Loose-Aggressive
    # exactly one of each label present -> tie broken alphabetically
    assert profiler.majority_style(["A", "B"]) == "Loose-Aggressive"


def test_majority_style_no_matching_profiles_returns_unrated():
    profiler = OpponentProfiler()
    assert profiler.majority_style(["ghost"]) == "Unrated"


def test_to_rows_from_rows_round_trip():
    profiler = OpponentProfiler()
    profiler._profiles["A"] = OpponentProfile(
        "A", hands_played=10, vpip_hands=5, pfr_hands=3, bets_raises=4, calls=2,
        fold_to_raise_opportunities=6, fold_to_raise_folds=2,
    )
    reloaded = OpponentProfiler.from_rows(profiler.to_rows())
    assert sorted(reloaded.to_rows()) == sorted(profiler.to_rows())
