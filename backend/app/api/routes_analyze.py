"""POST /api/analyze — Deck -> EquityCalculator -> draws -> DecisionEngine -> Explainer."""
from __future__ import annotations

import random

from fastapi import APIRouter, HTTPException

from ..advisor.decision import DecisionEngine, DecisionInput
from ..advisor.explain import Explainer
from ..engine.cards import parse_cards
from ..engine.draws import detect_draws, total_unique_outs
from ..engine.equity import EquityCalculator
from ..engine.evaluator import evaluate_hand
from ..engine.ranges import RangeModel
from ..schemas import AnalyzeRequest, AnalyzeResponse, DrawOut, EvByAction, OpponentProfile

router = APIRouter()

# Rough top-X% range mapped to a qualitative opponent style when no VPIP figure is given.
_STYLE_TOP_PERCENT = {"tight": 18.0, "loose": 55.0, "aggressive": 40.0, "passive": 45.0}


def _opponent_range(profile: OpponentProfile | None) -> set[str] | None:
    """Derive a top-X% preflop range to weight opponent sampling. None = uniform (no profile)."""
    if profile is None:
        return None
    if profile.vpip is not None:
        pct = max(1.0, min(100.0, profile.vpip * 100))
        return RangeModel.top_percent(pct)
    if profile.style_label:
        pct = _STYLE_TOP_PERCENT.get(profile.style_label.lower())
        if pct:
            return RangeModel.top_percent(pct)
    return None


def _position_note(position: int, n_players: int) -> str:
    if position == 0:
        label = "Button"
    elif position == 1:
        label = "Small Blind"
    elif position == 2:
        label = "Big Blind"
    else:
        remaining = max(1, n_players - 3)
        idx = position - 3
        third = remaining / 3
        if idx < third:
            label = "Early Position"
        elif idx < 2 * third:
            label = "Middle Position"
        else:
            label = "Late Position"
    return f"Position: {label} (seat {position} of {n_players})."


@router.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
    try:
        all_cards = parse_cards(req.hole_cards + req.board)  # raises on bad strings / duplicates
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e

    hole = (all_cards[0], all_cards[1])
    board = all_cards[2:]
    n_opponents = req.n_players - 1

    opp_range = _opponent_range(req.opponent_profile)
    opponent_ranges = [opp_range] * n_opponents if opp_range is not None else None

    try:
        equity_result = EquityCalculator(iterations=req.iterations).calculate(
            hero=hole,
            board=board,
            n_opponents=n_opponents,
            opponent_ranges=opponent_ranges,
            rng=random.Random(),
        )
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=422, detail=str(e)) from e

    hand_result = evaluate_hand(list(hole), board) if len(board) >= 3 else None
    if hand_result is not None:
        hand_strength = hand_result.hand_class
    else:
        canonical = RangeModel.canonical_hand(hole[0], hole[1])
        hand_strength = f"{canonical} (top {RangeModel.percentile(canonical):.1f}% of starting hands)"

    draws = detect_draws(list(hole), board) if len(board) in (3, 4) else []
    outs = total_unique_outs(draws) if draws else 0

    fold_prob = 0.40
    if req.opponent_profile and req.opponent_profile.fold_to_raise is not None:
        fold_prob = req.opponent_profile.fold_to_raise

    decision = DecisionEngine().evaluate(
        DecisionInput(
            equity=equity_result.equity,
            pot=req.pot,
            to_call=req.to_call,
            std_error=equity_result.std_error,
            opponent_fold_prob=fold_prob,
        )
    )

    pot_odds = req.to_call / (req.pot + req.to_call) if req.to_call > 0 else None

    explanation = Explainer().explain(
        hand_result=hand_result,
        draws=draws,
        equity=equity_result.equity,
        pot=req.pot,
        to_call=req.to_call,
        n_opponents=n_opponents,
        hole=hole,
        board=board,
    )
    if req.position is not None:
        explanation.append(_position_note(req.position, req.n_players))

    return AnalyzeResponse(
        recommendation=decision.recommendation.value,
        win_pct=equity_result.win * 100,
        tie_pct=equity_result.tie * 100,
        loss_pct=equity_result.loss * 100,
        equity_pct=equity_result.equity * 100,
        hand_strength=hand_strength,
        outs=outs,
        draws=[
            DrawOut(name=d.name, outs=d.outs, improve_probability=d.improve_probability)
            for d in draws
        ],
        pot_odds=pot_odds,
        ev_by_action=EvByAction(
            FOLD=decision.ev_by_action["FOLD"],
            CHECK=decision.ev_by_action.get("CHECK"),
            CALL=decision.ev_by_action.get("CALL"),
            RAISE=decision.ev_by_action.get("RAISE"),
        ),
        confidence=decision.confidence,
        explanation=explanation,
    )
