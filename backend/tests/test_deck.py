import random

import pytest

from app.engine.cards import Card
from app.engine.deck import Deck


def test_full_deck_has_52_cards():
    deck = Deck()
    assert len(deck) == 52
    deck.check_invariant()


def test_remove_marks_card_dealt():
    deck = Deck()
    card = Card.from_str("As")
    deck.remove(card)
    assert card not in deck.remaining
    assert card in deck.dealt
    assert len(deck) == 51
    deck.check_invariant()


def test_remove_duplicate_raises():
    deck = Deck()
    card = Card.from_str("As")
    deck.remove(card)
    with pytest.raises(ValueError):
        deck.remove(card)


def test_remove_already_dealt_card_raises():
    deck = Deck()
    rng = random.Random(1)
    dealt = deck.deal(5, rng)
    with pytest.raises(ValueError):
        deck.remove(dealt[0])


def test_deal_never_duplicates_and_counts_sum_to_52():
    deck = Deck()
    rng = random.Random(7)
    all_dealt: list[Card] = []
    for _ in range(10):
        all_dealt.extend(deck.deal(5, rng))
    assert len(all_dealt) == 50
    assert len(set(all_dealt)) == 50
    assert len(deck) + len(deck.dealt) == 52
    deck.check_invariant()


def test_deal_more_than_remaining_raises():
    deck = Deck()
    rng = random.Random(3)
    deck.deal(52, rng)
    with pytest.raises(ValueError):
        deck.deal(1, rng)


def test_clone_is_independent():
    deck = Deck()
    rng = random.Random(9)
    deck.deal(3, rng)
    clone = deck.clone()
    clone.deal(3, rng)
    assert len(deck) == 49
    assert len(clone) == 46
    deck.check_invariant()
    clone.check_invariant()
