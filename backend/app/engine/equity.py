"""Monte Carlo equity calculator over a real tracked deck."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .cards import Card
from .deck import Deck
from .evaluator import evaluate_hand
from .ranges import RangeModel


@dataclass(frozen=True)
class EquityResult:
    win: float
    tie: float
    loss: float
    equity: float  # mean pot share; exact even for multiway split pots (not simply win + tie/2)
    std_error: float
    iterations: int


class EquityCalculator:
    def __init__(self, iterations: int = 5000) -> None:
        self.iterations = iterations

    def calculate(
        self,
        hero: tuple[Card, Card],
        board: list[Card],
        n_opponents: int = 1,
        opponent_ranges: list[set[str]] | None = None,
        iterations: int | None = None,
        rng: random.Random | None = None,
    ) -> EquityResult:
        if len(board) not in (0, 3, 4, 5):
            raise ValueError("board must have 0, 3, 4, or 5 cards")
        if n_opponents < 1:
            raise ValueError("n_opponents must be >= 1")
        if opponent_ranges is not None and len(opponent_ranges) != n_opponents:
            raise ValueError("opponent_ranges length must match n_opponents")

        n_iter = iterations if iterations is not None else self.iterations
        rng = rng or random.Random()

        base_deck = Deck()
        for c in (*hero, *board):
            base_deck.remove(c)

        needed_board = 5 - len(board)
        outcomes: list[float] = []
        wins = ties = losses = 0

        for _ in range(n_iter):
            deck = base_deck.clone()
            opp_holes: list[tuple[Card, Card]] = []
            range_exhausted = False

            for i in range(n_opponents):
                if opponent_ranges is not None:
                    hand = RangeModel.sample(opponent_ranges[i], deck.remaining, rng)
                    if hand is None:
                        range_exhausted = True
                        break
                    deck.remove(hand[0])
                    deck.remove(hand[1])
                else:
                    hand = tuple(deck.deal(2, rng))
                opp_holes.append(hand)

            if range_exhausted:
                continue

            runout = deck.deal(needed_board, rng) if needed_board else []
            full_board = board + runout

            hero_rank = evaluate_hand(list(hero), full_board).rank
            opp_ranks = [evaluate_hand(list(h), full_board).rank for h in opp_holes]

            best_rank = min([hero_rank, *opp_ranks])
            winners = sum(1 for r in [hero_rank, *opp_ranks] if r == best_rank)

            if hero_rank == best_rank:
                share = 1.0 / winners
                if winners == 1:
                    wins += 1
                else:
                    ties += 1
                outcomes.append(share)
            else:
                losses += 1
                outcomes.append(0.0)

        n = len(outcomes)
        if n == 0:
            raise RuntimeError("no valid rollouts completed (opponent range too narrow for remaining deck?)")

        mean = sum(outcomes) / n
        variance = sum((o - mean) ** 2 for o in outcomes) / n
        std_error = math.sqrt(variance / n)

        return EquityResult(
            win=wins / n,
            tie=ties / n,
            loss=losses / n,
            equity=mean,
            std_error=std_error,
            iterations=n,
        )
