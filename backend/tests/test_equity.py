import random

import pytest

from app.engine.cards import Card
from app.engine.equity import EquityCalculator

TOLERANCE = 0.025  # +/-2.5% at 10k iterations, per test-plan spec


def test_aa_vs_kk_preflop():
    calc = EquityCalculator()
    hero = (Card.from_str("Ah"), Card.from_str("Ac"))
    rng = random.Random(42)
    result = calc.calculate(
        hero=hero, board=[], n_opponents=1, opponent_ranges=[{"KK"}], iterations=10000, rng=rng
    )
    assert abs(result.equity - 0.81) < TOLERANCE


def test_aks_vs_qq_preflop():
    calc = EquityCalculator()
    hero = (Card.from_str("Ah"), Card.from_str("Kh"))
    rng = random.Random(43)
    result = calc.calculate(
        hero=hero, board=[], n_opponents=1, opponent_ranges=[{"QQ"}], iterations=10000, rng=rng
    )
    assert abs(result.equity - 0.46) < TOLERANCE


def test_ako_vs_22_preflop():
    calc = EquityCalculator()
    hero = (Card.from_str("Ah"), Card.from_str("Kd"))  # offsuit
    rng = random.Random(44)
    result = calc.calculate(
        hero=hero, board=[], n_opponents=1, opponent_ranges=[{"22"}], iterations=10000, rng=rng
    )
    assert abs(result.equity - 0.47) < TOLERANCE


def test_flush_draw_sanity_vs_random_opponent():
    # Ah5h on Kh8h2c: nut-flush draw + an ace overcard vs. a fully random hand,
    # so equity should clear 50% comfortably but stay well short of a lock.
    calc = EquityCalculator()
    hero = (Card.from_str("Ah"), Card.from_str("5h"))
    board = [Card.from_str("Kh"), Card.from_str("8h"), Card.from_str("2c")]
    rng = random.Random(45)
    result = calc.calculate(hero=hero, board=board, n_opponents=1, iterations=10000, rng=rng)
    assert result.win + result.tie + result.loss == pytest.approx(1.0)
    assert 0.55 <= result.equity <= 0.80


def test_std_error_shrinks_with_more_iterations():
    calc = EquityCalculator()
    hero = (Card.from_str("Ah"), Card.from_str("Ac"))
    small = calc.calculate(
        hero=hero, board=[], n_opponents=1, opponent_ranges=[{"KK"}],
        iterations=500, rng=random.Random(1),
    )
    large = calc.calculate(
        hero=hero, board=[], n_opponents=1, opponent_ranges=[{"KK"}],
        iterations=10000, rng=random.Random(1),
    )
    assert large.std_error < small.std_error
