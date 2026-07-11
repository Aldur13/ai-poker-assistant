"""BluffTracker: board texture classification, frequency smoothing/clamping, round-trip."""
from __future__ import annotations

from app.engine.cards import Card
from app.learning.bluff import BLUFF_FREQ_MAX, BLUFF_FREQ_MIN, BluffTracker, board_texture


def _board(strs: list[str]) -> list[Card]:
    return [Card.from_str(s) for s in strs]


def test_board_texture_classification():
    assert board_texture([]) == "NONE"
    assert board_texture(_board(["Ah", "Ad", "2c"])) == "PAIRED"
    assert board_texture(_board(["2h", "7h", "Kh"])) == "MONOTONE"
    assert board_texture(_board(["2h", "7h", "Kc"])) == "TWO_TONE"
    assert board_texture(_board(["4h", "6c", "8d"])) == "CONNECTED"  # span 4, no pair/flush
    assert board_texture(_board(["2h", "8c", "Kd"])) == "DRY"  # span 11, rainbow


def test_bluff_frequency_default_prior_for_unseen_state():
    tracker = BluffTracker()
    assert tracker.bluff_frequency("no-data") == 0.20


def test_bluff_frequency_clamped_after_many_successes():
    tracker = BluffTracker()
    for _ in range(200):
        tracker.record("S", success=True, chip_return=10.0)
    assert tracker.bluff_frequency("S") == BLUFF_FREQ_MAX


def test_bluff_frequency_clamped_after_many_failures():
    tracker = BluffTracker()
    for _ in range(200):
        tracker.record("S", success=False, chip_return=-5.0)
    assert tracker.bluff_frequency("S") == BLUFF_FREQ_MIN


def test_bluff_state_key_format_and_chips_tracking():
    tracker = BluffTracker()
    key = BluffTracker.bluff_state_key("EARLY", "2", "DRY", "Tight-Passive")
    tracker.record(key, success=True, chip_return=15.0)
    tracker.record(key, success=False, chip_return=-8.0)
    rows = tracker.to_rows()
    assert rows == [(key, 2, 1, 15.0, 8.0)]


def test_overall_success_rate():
    tracker = BluffTracker()
    tracker.record("A", success=True, chip_return=5.0)
    tracker.record("A", success=False, chip_return=-5.0)
    tracker.record("B", success=True, chip_return=5.0)
    assert tracker.overall_success_rate() == 2 / 3


def test_to_rows_from_rows_round_trip():
    tracker = BluffTracker()
    tracker.record("A", success=True, chip_return=12.0)
    tracker.record("B", success=False, chip_return=-3.0)
    reloaded = BluffTracker.from_rows(tracker.to_rows())
    assert sorted(reloaded.to_rows()) == sorted(tracker.to_rows())
