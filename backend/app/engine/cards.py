"""Immutable playing-card representation with treys interop."""
from __future__ import annotations

from dataclasses import dataclass

from treys import Card as _TreysCard

RANK_CHARS = "23456789TJQKA"
SUIT_CHARS = "shdc"

RANK_TO_INT = {c: i + 2 for i, c in enumerate(RANK_CHARS)}
INT_TO_RANK = {v: k for k, v in RANK_TO_INT.items()}


@dataclass(frozen=True, order=True)
class Card:
    """rank: 2..14 (14 = Ace). suit: one of 's', 'h', 'd', 'c'."""

    rank: int
    suit: str

    def __post_init__(self) -> None:
        if not (2 <= self.rank <= 14):
            raise ValueError(f"rank must be in 2..14, got {self.rank}")
        if self.suit not in SUIT_CHARS:
            raise ValueError(f"suit must be one of {SUIT_CHARS!r}, got {self.suit!r}")

    @classmethod
    def from_str(cls, s: str) -> "Card":
        if len(s) != 2:
            raise ValueError(f"card string must be 2 chars, got {s!r}")
        rank_char, suit_char = s[0].upper(), s[1].lower()
        if rank_char not in RANK_TO_INT:
            raise ValueError(f"invalid rank char {rank_char!r} in {s!r}")
        if suit_char not in SUIT_CHARS:
            raise ValueError(f"invalid suit char {suit_char!r} in {s!r}")
        return cls(RANK_TO_INT[rank_char], suit_char)

    @classmethod
    def from_treys(cls, card_int: int) -> "Card":
        return cls.from_str(_TreysCard.int_to_str(card_int))

    def to_treys(self) -> int:
        return _TreysCard.new(str(self))

    def __str__(self) -> str:
        return f"{INT_TO_RANK[self.rank]}{self.suit}"

    def __repr__(self) -> str:
        return f"Card({str(self)!r})"


def parse_cards(strs: list[str]) -> list[Card]:
    """Parse a list of card strings, raising on duplicates within the list."""
    cards = [Card.from_str(s) for s in strs]
    if len(set(cards)) != len(cards):
        raise ValueError(f"duplicate card in {strs!r}")
    return cards
