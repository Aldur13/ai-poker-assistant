"""State abstraction: determinism, bucket boundaries, position classing."""
from __future__ import annotations

from app.engine.cards import Card
from app.learning.abstraction import (
    compute_state_key,
    describe_state_key,
    opponent_count_bucket,
    position_class,
    postflop_strength_bucket,
    pot_odds_bucket,
    preflop_strength_bucket,
)
from app.sim.betting import ActionView


def _view(**overrides) -> ActionView:
    defaults = dict(
        seat=0,
        hole=(Card.from_str("Ah"), Card.from_str("Kh")),
        board=[],
        street="PREFLOP",
        pot=3,
        to_call=2,
        stack=198,
        min_raise_to=4,
        max_raise_to=200,
        legal_actions=frozenset(),
        button_seat=0,
        n_players=6,
        live_seats=(0, 1, 2, 3, 4, 5),
    )
    defaults.update(overrides)
    return ActionView(**defaults)


def test_preflop_strength_bucket_extremes():
    aa = (Card.from_str("As"), Card.from_str("Ah"))
    seven_two = (Card.from_str("7c"), Card.from_str("2d"))
    assert preflop_strength_bucket(aa) == 4  # top quintile -> strongest bucket
    assert preflop_strength_bucket(seven_two) == 0  # bottom quintile -> weakest bucket


def test_postflop_strength_bucket_thresholds():
    # combined = made*6 + min(outs,15)*2, bucketed at 4/10/18/30 (see abstraction.py docstring)
    assert postflop_strength_bucket(0, 0) == 0  # combined 0
    assert postflop_strength_bucket(1, 0) == 1  # combined 6
    assert postflop_strength_bucket(2, 0) == 2  # combined 12
    assert postflop_strength_bucket(4, 0) == 3  # combined 24 (made straight)
    assert postflop_strength_bucket(6, 0) == 4  # combined 36 (full house)
    # a big draw with no made hand should count for something even at "air"
    assert postflop_strength_bucket(0, 9) == 3  # combined 18 (flush draw alone, 9 outs)


def test_position_class_heads_up():
    assert position_class(seat=0, button_seat=0, n_players=2) == "LATE"
    assert position_class(seat=1, button_seat=0, n_players=2) == "BLINDS"


def test_position_class_six_max_button_always_late():
    # button_seat=2, n=6: SB=3, BB=4, non-blind action order = [5,0,1,2]
    assert position_class(3, button_seat=2, n_players=6) == "BLINDS"
    assert position_class(4, button_seat=2, n_players=6) == "BLINDS"
    assert position_class(5, button_seat=2, n_players=6) == "EARLY"
    assert position_class(2, button_seat=2, n_players=6) == "LATE"  # the button itself


def test_opponent_count_bucket_boundaries():
    assert opponent_count_bucket(0) == "1"
    assert opponent_count_bucket(1) == "1"
    assert opponent_count_bucket(2) == "2"
    assert opponent_count_bucket(3) == "3+"
    assert opponent_count_bucket(5) == "3+"


def test_pot_odds_bucket_boundaries():
    assert pot_odds_bucket(0, 10) == "0"
    assert pot_odds_bucket(1, 100) == "L"  # ratio ~0.0099
    assert pot_odds_bucket(30, 70) == "M"  # ratio 0.30
    assert pot_odds_bucket(45, 55) == "H"  # ratio 0.45
    assert pot_odds_bucket(60, 40) == "X"  # ratio 0.60


def test_compute_state_key_is_deterministic_and_discriminating():
    v1 = _view()
    v2 = _view()
    assert compute_state_key(v1) == compute_state_key(v2)

    v3 = _view(hole=(Card.from_str("7c"), Card.from_str("2d")))
    assert compute_state_key(v1) != compute_state_key(v3)


def test_describe_state_key_is_readable():
    key = compute_state_key(_view())
    desc = describe_state_key(key)
    assert "Preflop" in desc
    assert key != desc  # actually expanded, not just echoed back
