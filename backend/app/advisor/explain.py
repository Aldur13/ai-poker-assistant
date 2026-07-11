"""Deterministic reasoning strings from computed features. No LLM calls."""
from __future__ import annotations

import math
from typing import Optional, Sequence

from ..engine.cards import Card
from ..engine.draws import Draw
from ..engine.evaluator import HandResult
from ..engine.ranges import RangeModel

RANK_NAMES = {
    14: "Ace", 13: "King", 12: "Queen", 11: "Jack", 10: "Ten",
    9: "Nine", 8: "Eight", 7: "Seven", 6: "Six", 5: "Five",
    4: "Four", 3: "Three", 2: "Two",
}


def _card_removal_notes(hole: Sequence[Card], board: Sequence[Card]) -> list[str]:
    """Exact-combo notes, e.g. two Kings visible -> pocket Kings 6x less likely."""
    counts: dict[int, int] = {}
    for c in (*hole, *board):
        counts[c.rank] = counts.get(c.rank, 0) + 1

    notes: list[str] = []
    for rank in sorted(counts, reverse=True):
        count = counts[rank]
        if count < 2:
            continue
        name = RANK_NAMES[rank]
        total_combos = math.comb(4, 2)
        remaining_combos = math.comb(4 - count, 2)
        if remaining_combos == 0:
            notes.append(f"All four {name}s are visible: no pocket {name}s possible for opponents.")
        else:
            factor = total_combos / remaining_combos
            notes.append(
                f"{count} {name}s visible: pocket {name}s are {factor:.0f}x less likely "
                f"({remaining_combos}/{total_combos} combos remain)."
            )
    return notes


class Explainer:
    def explain(
        self,
        hand_result: Optional[HandResult],
        draws: list[Draw],
        equity: float,
        pot: float,
        to_call: float,
        n_opponents: int,
        hole: Sequence[Card],
        board: Sequence[Card],
    ) -> list[str]:
        lines: list[str] = []

        if hand_result is not None:
            lines.append(f"Current hand: {hand_result.hand_class}.")
        else:
            hand = RangeModel.canonical_hand(hole[0], hole[1])
            pct = RangeModel.percentile(hand)
            lines.append(f"Starting hand: {hand} (top {pct:.1f}% of starting hands).")

        if draws:
            for d in draws:
                lines.append(f"{d.name}: {d.outs} outs (~{d.improve_probability * 100:.1f}% to improve).")
        elif board:
            lines.append("No live draws detected on this board.")

        if to_call > 0:
            pot_odds = to_call / (pot + to_call)
            verdict = "favorable" if equity > pot_odds else "unfavorable"
            lines.append(
                f"Pot odds require {pot_odds * 100:.1f}% equity to call; "
                f"your equity is {equity * 100:.1f}% ({verdict})."
            )
        else:
            lines.append(f"No bet to face; your equity is {equity * 100:.1f}%.")

        lines.extend(_card_removal_notes(hole, board))

        if n_opponents > 1:
            lines.append(
                f"{n_opponents} opponents at the table reduce your equity relative to heads-up "
                f"(more chances someone connects with the board)."
            )

        return lines
