"""PolicyTable: softmax sanity (better avg return -> higher pick probability), epsilon
floor, update accumulation, and the persistence round-trip shape (to_rows/from_rows)."""
from __future__ import annotations

import random

from app.learning.policy import PolicyTable


def test_choose_favors_action_with_higher_avg_return():
    table = PolicyTable(temperature=8.0)
    for _ in range(20):
        table.update("S", "RAISE", 50.0)
        table.update("S", "FOLD", -1.0)

    rng = random.Random(1)
    counts = {"RAISE": 0, "FOLD": 0}
    for _ in range(500):
        counts[table.choose("S", ["RAISE", "FOLD"], rng, epsilon=0.1)] += 1

    assert counts["RAISE"] > counts["FOLD"]
    # epsilon=0.1 floor means FOLD should still get picked sometimes, not zero
    assert counts["FOLD"] > 0


def test_epsilon_one_is_approximately_uniform():
    table = PolicyTable()
    for _ in range(20):
        table.update("S", "RAISE", 1000.0)  # huge gap; without the epsilon floor RAISE would dominate
        table.update("S", "FOLD", -1000.0)

    rng = random.Random(2)
    counts = {"RAISE": 0, "FOLD": 0}
    n = 4000
    for _ in range(n):
        counts[table.choose("S", ["RAISE", "FOLD"], rng, epsilon=1.0)] += 1

    # epsilon=1.0 means pure uniform regardless of avg_return spread
    assert abs(counts["RAISE"] / n - 0.5) < 0.05
    assert abs(counts["FOLD"] / n - 0.5) < 0.05


def test_choose_single_legal_action_shortcircuits():
    table = PolicyTable()
    rng = random.Random(3)
    assert table.choose("unseen-state", ["CHECK"], rng, epsilon=0.5) == "CHECK"


def test_update_accumulates_visits_and_average():
    table = PolicyTable()
    table.update("S", "CALL", 10.0)
    table.update("S", "CALL", -4.0)
    table.update("S", "CALL", 6.0)
    entry = table.action_values("S")["CALL"]
    assert entry.visits == 3
    assert entry.total_return == 12.0
    assert entry.avg_return == 4.0


def test_has_state_false_until_first_update():
    table = PolicyTable()
    assert table.has_state("S") is False
    table.update("S", "FOLD", 0.0)
    assert table.has_state("S") is True


def test_to_rows_from_rows_round_trip():
    table = PolicyTable(temperature=5.0)
    table.update("S1", "FOLD", -1.0)
    table.update("S1", "RAISE", 20.0)
    table.update("S2", "CALL", 3.0)

    rows = table.to_rows()
    reloaded = PolicyTable.from_rows(rows, temperature=5.0)
    assert sorted(reloaded.to_rows()) == sorted(rows)
    assert reloaded.states_learned == 2


def test_top_states_ranked_by_total_visits():
    table = PolicyTable()
    for _ in range(10):
        table.update("popular", "CALL", 1.0)
    for _ in range(3):
        table.update("rare", "FOLD", 1.0)

    top = table.top_states(5)
    assert top[0]["state_key"] == "popular"
    assert top[0]["total_visits"] == 10
