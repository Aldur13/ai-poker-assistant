"""52-card deck tracker. Structurally prevents duplicate/impossible deals."""
from __future__ import annotations

import random

from .cards import Card, RANK_TO_INT, SUIT_CHARS


def _full_deck() -> set[Card]:
    return {Card(rank, suit) for rank in RANK_TO_INT.values() for suit in SUIT_CHARS}


class Deck:
    __slots__ = ("_remaining", "_dealt")

    def __init__(self, remaining: set[Card] | None = None, dealt: set[Card] | None = None) -> None:
        if remaining is None and dealt is None:
            self._remaining = _full_deck()
            self._dealt: set[Card] = set()
        else:
            self._remaining = set(remaining) if remaining is not None else set()
            self._dealt = set(dealt) if dealt is not None else set()

    @property
    def remaining(self) -> frozenset[Card]:
        return frozenset(self._remaining)

    @property
    def dealt(self) -> frozenset[Card]:
        return frozenset(self._dealt)

    def __len__(self) -> int:
        return len(self._remaining)

    def __contains__(self, card: Card) -> bool:
        return card in self._remaining

    def remove(self, card: Card) -> None:
        if card in self._dealt:
            raise ValueError(f"card {card} already dealt/removed")
        if card not in self._remaining:
            raise ValueError(f"card {card} not in remaining deck")
        self._remaining.discard(card)
        self._dealt.add(card)

    def deal(self, n: int, rng: random.Random) -> list[Card]:
        if n < 0:
            raise ValueError("n must be non-negative")
        if n > len(self._remaining):
            raise ValueError(f"cannot deal {n} cards, only {len(self._remaining)} remaining")
        if n == 0:
            return []
        cards = rng.sample(sorted(self._remaining), n)
        for c in cards:
            self.remove(c)
        return cards

    def clone(self) -> "Deck":
        return Deck(remaining=set(self._remaining), dealt=set(self._dealt))

    def check_invariant(self) -> None:
        assert len(self._remaining) + len(self._dealt) == 52, "remaining + dealt must equal 52"
        assert not (self._remaining & self._dealt), "a card cannot be both remaining and dealt"
