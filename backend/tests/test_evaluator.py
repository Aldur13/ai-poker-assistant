import pytest

from app.engine.cards import Card
from app.engine.evaluator import evaluate_hand


def test_wheel_straight():
    hole = [Card.from_str("Ah"), Card.from_str("2c")]
    board = [Card.from_str("3h"), Card.from_str("4s"), Card.from_str("5d")]
    result = evaluate_hand(hole, board)
    assert result.hand_class == "Straight"


def test_royal_flush():
    hole = [Card.from_str("Ah"), Card.from_str("Kh")]
    board = [Card.from_str("Qh"), Card.from_str("Jh"), Card.from_str("Th")]
    result = evaluate_hand(hole, board)
    assert result.hand_class == "Royal Flush"
    assert result.rank == 1


def test_steel_wheel_is_straight_flush_not_royal():
    hole = [Card.from_str("Ah"), Card.from_str("2h")]
    board = [Card.from_str("3h"), Card.from_str("4h"), Card.from_str("5h")]
    result = evaluate_hand(hole, board)
    assert result.hand_class == "Straight Flush"
    assert result.rank != 1


def test_four_of_a_kind():
    hole = [Card.from_str("Kd"), Card.from_str("Kc")]
    board = [Card.from_str("Kh"), Card.from_str("Ks"), Card.from_str("2c")]
    result = evaluate_hand(hole, board)
    assert result.hand_class == "Four of a Kind"


def test_board_plays_tie():
    # Board itself is a straight flush; neither hole card improves it, so both tie.
    board = [
        Card.from_str("Th"), Card.from_str("Jh"), Card.from_str("Qh"),
        Card.from_str("Kh"), Card.from_str("9h"),
    ]
    hole_a = [Card.from_str("2c"), Card.from_str("7d")]
    hole_b = [Card.from_str("3c"), Card.from_str("8d")]
    result_a = evaluate_hand(hole_a, board)
    result_b = evaluate_hand(hole_b, board)
    assert result_a.ties(result_b)
    assert result_a == result_b


def test_beats_and_ordering():
    two_pair = evaluate_hand(
        [Card.from_str("Ah"), Card.from_str("Ac")],
        [Card.from_str("Kd"), Card.from_str("Kc"), Card.from_str("2c")],
    )
    high_card = evaluate_hand(
        [Card.from_str("7h"), Card.from_str("2c")],
        [Card.from_str("Kd"), Card.from_str("9c"), Card.from_str("3c")],
    )
    assert two_pair.hand_class == "Two Pair"
    assert high_card.hand_class == "High Card"
    assert two_pair.beats(high_card)
    assert two_pair > high_card
    assert not high_card.beats(two_pair)


def test_evaluate_requires_5_6_or_7_cards():
    with pytest.raises(ValueError):
        evaluate_hand([Card.from_str("Ah")], [])
