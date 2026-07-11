"""Trainer end-to-end on a scripted HandRecord: Monte Carlo returns land on the right
seat's decisions, bluff tagging fires only on low-strength bets/raises, and the profiler
gets updated too."""
from __future__ import annotations

from app.engine.cards import Card
from app.learning.abstraction import compute_state_key
from app.learning.trainer import Trainer, replay_decisions
from app.sim.betting import ActionView
from app.sim.game import DecisionLogEntry, HandRecord

# Seat 0: 7c2d (worst canonical hand) — guarantees a low preflop strength bucket.
# Seat 1: AsAh (best canonical hand) — guarantees the top preflop strength bucket.
SEAT0_HOLE = (Card.from_str("7c"), Card.from_str("2d"))
SEAT1_HOLE = (Card.from_str("As"), Card.from_str("Ah"))


def _scripted_hand() -> HandRecord:
    decisions = [
        # seat 1 (button, LATE) opens preflop with AA
        DecisionLogEntry(seat=1, street="PREFLOP", action="RAISE", amount=6, pot_before=3, to_call=0),
        # seat 0 (BB, weak hand) calls anyway — a bad call, but agents can misplay
        DecisionLogEntry(seat=0, street="PREFLOP", action="CALL", amount=4, pot_before=9, to_call=4),
        # seat 0 bets the flop as a pure bluff (weak preflop hand -> low strength bucket)
        DecisionLogEntry(seat=0, street="FLOP", action="BET", amount=10, pot_before=16, to_call=0),
        # seat 1 folds to the bluff
        DecisionLogEntry(seat=1, street="FLOP", action="FOLD", amount=0, pot_before=26, to_call=10),
    ]
    return HandRecord(
        hand_number=0,
        button_seat=1,
        starting_stacks={0: 200, 1: 200},
        hole_cards={0: SEAT0_HOLE, 1: SEAT1_HOLE},
        board=[Card.from_str("Kc"), Card.from_str("8d"), Card.from_str("3h")],
        decisions=decisions,
        winners={0: 26},
        final_stacks={0: 216, 1: 184},
        net_chips={0: 16, 1: -16},  # seat 0's bluff wins the pot; net matches starting_stacks delta
    )


def test_replay_decisions_reconstructs_state_and_bluff_flag():
    record = _scripted_hand()
    replay = replay_decisions(record)
    assert len(replay) == 4

    seat1_raise = replay[0]
    assert seat1_raise.entry.seat == 1
    assert seat1_raise.features.street == "PREFLOP"
    assert seat1_raise.features.strength == 4  # AA -> top quintile
    assert not seat1_raise.is_bluff  # strong hand, not a bluff

    seat0_bluff = replay[2]
    assert seat0_bluff.entry.seat == 0
    assert seat0_bluff.entry.action == "BET"
    assert seat0_bluff.features.strength <= 1  # 72o preflop -> weak bucket carries forward
    assert seat0_bluff.is_bluff

    # opponents_at_decision excludes the actor and reflects the street's live set
    assert seat0_bluff.opponents_at_decision == (1,)


def test_trainer_assigns_hand_net_chips_as_the_return_for_every_decision():
    trainer = Trainer()
    record = _scripted_hand()
    trainer.observe(record, seat_names={0: "Hero", 1: "Villain"})

    # every seat-0 decision should have been updated with seat 0's net_chips (+16), and
    # every seat-1 decision with seat 1's net_chips (-16) — same terminal MC return per seat.
    for df in replay_decisions(record):
        expected_return = float(record.net_chips[df.entry.seat])
        entry = trainer.policy.action_values(df.state_key).get(df.entry.action)
        assert entry is not None
        assert entry.avg_return == expected_return


def test_trainer_records_exactly_one_bluff_and_marks_it_a_success():
    trainer = Trainer()
    record = _scripted_hand()
    trainer.observe(record, seat_names={0: "Hero", 1: "Villain"})

    assert trainer.bluff.overall_success_rate() == 1.0  # the one bluff attempt won the pot
    rows = trainer.bluff.to_rows()
    assert len(rows) == 1
    _, attempts, successes, chips_won, chips_lost = rows[0]
    assert attempts == 1
    assert successes == 1
    assert chips_won == 16.0
    assert chips_lost == 0.0


def test_trainer_updates_profiler_hands_and_vpip():
    trainer = Trainer()
    record = _scripted_hand()
    trainer.observe(record, seat_names={0: "Hero", 1: "Villain"})

    hero = trainer.profiler.get("Hero")
    villain = trainer.profiler.get("Villain")
    assert hero.hands_played == villain.hands_played == 1
    assert hero.vpip == 1.0  # called preflop
    assert villain.vpip == 1.0  # raised preflop
    assert villain.pfr == 1.0


def test_compute_state_key_matches_between_live_view_and_replay():
    """Sanity-check that Trainer's offline reconstruction agrees with what a live agent
    would have computed via the same ActionView -> compute_state_key path."""
    record = _scripted_hand()
    df = replay_decisions(record)[0]  # seat 1's preflop open
    view = ActionView(
        seat=1,
        hole=SEAT1_HOLE,
        board=[],
        street="PREFLOP",
        pot=3,
        to_call=0,
        stack=194,
        min_raise_to=6,
        max_raise_to=200,
        legal_actions=frozenset(),
        button_seat=1,
        n_players=2,
        live_seats=(0, 1),
    )
    assert compute_state_key(view) == df.state_key
