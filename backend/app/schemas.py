"""Pydantic request/response models for /api/analyze. Routes are wired in Phase 3."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, field_validator


class OpponentProfile(BaseModel):
    style_label: Optional[str] = None
    vpip: Optional[float] = Field(default=None, ge=0, le=1)
    pfr: Optional[float] = Field(default=None, ge=0, le=1)
    fold_to_raise: Optional[float] = Field(default=None, ge=0, le=1)


class AnalyzeRequest(BaseModel):
    hole_cards: list[str] = Field(..., min_length=2, max_length=2)
    board: list[str] = Field(default_factory=list)
    n_players: int = Field(..., ge=2, le=10)
    position: Optional[str] = None
    stacks: Optional[list[float]] = None
    pot: float = Field(..., ge=0)
    to_call: float = Field(default=0, ge=0)
    action_history: Optional[list[str]] = None
    opponent_profile: Optional[OpponentProfile] = None
    iterations: int = Field(default=5000, ge=100, le=200_000)

    @field_validator("board")
    @classmethod
    def _board_length(cls, v: list[str]) -> list[str]:
        if len(v) not in (0, 3, 4, 5):
            raise ValueError("board must have 0, 3, 4, or 5 cards")
        return v


class DrawOut(BaseModel):
    name: str
    outs: int
    improve_probability: float


class EvByAction(BaseModel):
    FOLD: float
    CHECK: Optional[float] = None
    CALL: Optional[float] = None
    RAISE: Optional[float] = None


class AnalyzeResponse(BaseModel):
    recommendation: str
    win_pct: float
    tie_pct: float
    loss_pct: float
    hand_strength: str
    outs: list[DrawOut]
    draws: list[DrawOut]
    pot_odds: Optional[float] = None
    ev_by_action: EvByAction
    confidence: float
    explanation: list[str]
