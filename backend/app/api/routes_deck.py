"""POST /api/deck/track — known cards in, remaining-deck composition out."""
from __future__ import annotations

import math

from fastapi import APIRouter, HTTPException

from ..engine.cards import INT_TO_RANK, RANK_CHARS, SUIT_CHARS, parse_cards
from ..engine.deck import Deck
from ..schemas import DeckTrackRequest, DeckTrackResponse

router = APIRouter()

RANK_NAMES = {
    "A": "Ace", "K": "King", "Q": "Queen", "J": "Jack", "T": "Ten",
    "9": "Nine", "8": "Eight", "7": "Seven", "6": "Six", "5": "Five",
    "4": "Four", "3": "Three", "2": "Two",
}


@router.post("/api/deck/track", response_model=DeckTrackResponse)
def track(req: DeckTrackRequest) -> DeckTrackResponse:
    try:
        known = parse_cards(req.known_cards)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e

    deck = Deck()
    try:
        for c in known:
            deck.remove(c)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e

    remaining = sorted(deck.remaining, key=lambda c: (c.rank, c.suit))

    rank_counts = {r: 0 for r in RANK_CHARS}
    suit_counts = {s: 0 for s in SUIT_CHARS}
    for c in remaining:
        rank_char = INT_TO_RANK[c.rank]
        rank_counts[rank_char] += 1
        suit_counts[c.suit] += 1

    visible_rank_counts: dict[str, int] = {}
    for c in known:
        rank_char = INT_TO_RANK[c.rank]
        visible_rank_counts[rank_char] = visible_rank_counts.get(rank_char, 0) + 1

    notes: list[str] = []
    for rank_char in RANK_CHARS:
        count = visible_rank_counts.get(rank_char, 0)
        if count == 0:
            continue
        name = RANK_NAMES[rank_char]
        total_combos = math.comb(4, 2)
        remaining_combos = math.comb(4 - count, 2)
        if remaining_combos == 0:
            notes.append(f"All 4 {name}s are visible: no pocket {name}s remain.")
        else:
            notes.append(
                f"{count} {name}{'s' if count > 1 else ''} visible: "
                f"{remaining_combos}/{total_combos} pocket {name}s combos remain."
            )

    return DeckTrackResponse(
        remaining_count=len(remaining),
        remaining_cards=[str(c) for c in remaining],
        rank_counts=rank_counts,
        suit_counts=suit_counts,
        notes=notes,
    )
