"""Pydantic request/response models for /api/analyze. Routes are wired in Phase 3."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class OpponentProfile(BaseModel):
    style_label: Optional[str] = None
    vpip: Optional[float] = Field(default=None, ge=0, le=1)
    pfr: Optional[float] = Field(default=None, ge=0, le=1)
    fold_to_raise: Optional[float] = Field(default=None, ge=0, le=1)


class AnalyzeRequest(BaseModel):
    hole_cards: list[str] = Field(..., min_length=2, max_length=2)
    board: list[str] = Field(default_factory=list)
    n_players: int = Field(..., ge=2, le=10)
    position: Optional[int] = Field(default=None, ge=0, description="0-indexed seat, 0=button")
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

    @model_validator(mode="after")
    def _cross_field_checks(self) -> "AnalyzeRequest":
        if self.position is not None and self.position >= self.n_players:
            raise ValueError(
                f"position {self.position} out of range for n_players={self.n_players} "
                f"(must be 0..{self.n_players - 1})"
            )
        if self.stacks is not None and len(self.stacks) != self.n_players:
            raise ValueError(f"stacks must have exactly n_players ({self.n_players}) entries")
        return self


class DrawOut(BaseModel):
    name: str
    outs: int
    improve_probability: float


class EvByAction(BaseModel):
    FOLD: float
    CHECK: Optional[float] = None
    CALL: Optional[float] = None
    RAISE: Optional[float] = None


class DeckTrackRequest(BaseModel):
    known_cards: list[str] = Field(default_factory=list, max_length=52)


class DeckTrackResponse(BaseModel):
    remaining_count: int
    remaining_cards: list[str]
    rank_counts: dict[str, int]  # rank char -> remaining count in deck
    suit_counts: dict[str, int]  # suit char -> remaining count in deck
    notes: list[str]  # e.g. remaining pocket-pair combos for ranks with visible cards


class AnalyzeResponse(BaseModel):
    recommendation: str
    win_pct: float
    tie_pct: float
    loss_pct: float
    equity_pct: float  # exact mean pot share (== win_pct + tie_pct/n only in the 2-way case)
    hand_strength: str
    outs: int  # flat total from draws.total_unique_outs()
    draws: list[DrawOut]  # detailed per-draw breakdown (flush draw, OESD, etc.)
    pot_odds: Optional[float] = None
    ev_by_action: EvByAction
    confidence: float
    explanation: list[str]
