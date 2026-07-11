from app.engine.cards import Card
from app.engine.draws import detect_draws, total_unique_outs


def test_flush_draw_9_outs():
    hole = [Card.from_str("Ah"), Card.from_str("5h")]
    board = [Card.from_str("Kh"), Card.from_str("8h"), Card.from_str("2c")]
    draws = detect_draws(hole, board)
    flush = next(d for d in draws if d.name == "Flush Draw")
    assert flush.outs == 9


def test_oesd_8_outs():
    hole = [Card.from_str("5c"), Card.from_str("6d")]
    board = [Card.from_str("7h"), Card.from_str("8s"), Card.from_str("2c")]
    draws = detect_draws(hole, board)
    straight = next(d for d in draws if "Straight" in d.name)
    assert straight.name == "Open-Ended Straight Draw"
    assert straight.outs == 8


def test_gutshot_4_outs():
    hole = [Card.from_str("5c"), Card.from_str("7d")]
    board = [Card.from_str("8h"), Card.from_str("9s"), Card.from_str("2c")]
    draws = detect_draws(hole, board)
    straight = next(d for d in draws if "Straight" in d.name)
    assert straight.name == "Gutshot Straight Draw"
    assert straight.outs == 4


def test_combined_draw_no_double_count():
    # Jh Th on Qh 9h 2c: flush draw (hearts, 9 outs) + OESD needing 8/K (8 outs);
    # Kh and 8h each complete both draws, so the union must be less than the naive sum.
    hole = [Card.from_str("Jh"), Card.from_str("Th")]
    board = [Card.from_str("Qh"), Card.from_str("9h"), Card.from_str("2c")]
    draws = detect_draws(hole, board)
    total_individual = sum(d.outs for d in draws)
    combined = total_unique_outs(draws)
    assert combined < total_individual
    assert combined == 15  # 9 hearts + 8 straight outs - 2 shared (Kh, 8h)


def test_set_draw_pocket_pair():
    hole = [Card.from_str("7c"), Card.from_str("7d")]
    board = [Card.from_str("Kh"), Card.from_str("2s"), Card.from_str("3c")]
    draws = detect_draws(hole, board)
    set_draw = next(d for d in draws if d.name == "Set Draw")
    assert set_draw.outs == 2


def test_overcards_detected():
    hole = [Card.from_str("Ah"), Card.from_str("Kd")]
    board = [Card.from_str("8h"), Card.from_str("7s"), Card.from_str("2c")]
    draws = detect_draws(hole, board)
    overcard_names = [d.name for d in draws if d.name.startswith("Overcard")]
    assert len(overcard_names) == 2
