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


# --- Simulator (Phase 4) ---


class SimulateStartRequest(BaseModel):
    n_players: int = Field(..., ge=2, le=6)
    agent_types: list[str] = Field(..., min_length=2, max_length=6)
    n_hands: int = Field(..., ge=1, le=1_000_000)
    seed: Optional[int] = None
    learning_enabled: bool = False

    @model_validator(mode="after")
    def _check_lengths(self) -> "SimulateStartRequest":
        if len(self.agent_types) != self.n_players:
            raise ValueError("agent_types length must equal n_players")
        return self


class SimulateStartResponse(BaseModel):
    run_id: str


class SimulateStopRequest(BaseModel):
    run_id: str


class AgentStatSnapshot(BaseModel):
    seat: int
    name: str
    hands_played: int
    hands_won: int
    net_chips: int
    win_rate: float
    vpip: float


class RecentHandSummary(BaseModel):
    hand_number: int
    board: list[str]
    pot: int
    winners: dict[str, int]  # seat (JSON keys are strings) -> chips won


class SimulateSnapshot(BaseModel):
    status: str  # running | stopped | done
    hands_played: int
    hands_per_sec: float
    agents: list[AgentStatSnapshot]
    recent_hands: list[RecentHandSummary]


# --- Learning stats (Phase 5) ---


class ActionMixEntry(BaseModel):
    visits: int
    avg_return: float


class StateSummary(BaseModel):
    state_key: str
    description: str
    total_visits: int
    actions: dict[str, ActionMixEntry]


class LearningCurvePoint(BaseModel):
    hand_number: int
    avg_return_cumulative: float
    win_rate_cumulative: float
    avg_return_window: float
    win_rate_window: float


class LearningStatsResponse(BaseModel):
    states_learned: int
    top_states: list[StateSummary]
    bluff_success_rate: float
    curve: list[LearningCurvePoint]
    net_chips_total: float
    hands_sampled: int


class OpponentProfileSummary(BaseModel):
    name: str
    hands_played: int
    vpip: float
    pfr: float
    aggression_factor: float
    fold_to_raise: float
    style_label: str


class OpponentStatsResponse(BaseModel):
    profiles: list[OpponentProfileSummary]
