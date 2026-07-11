"""SQLAlchemy models — see plan's "Database Design (SQLite)" section for the schema.

`opponent_profiles` deliberately stores raw counters (hands_played, vpip_hands,
bets_raises, ...) rather than the plan's listed derived ratios (vpip, pfr, aggression
factor, fold_to_raise) — the ratios are exposed as `OpponentProfile` properties at read
time (see learning/opponents.py). Persisting the raw counts instead of the derived floats
means a save/reload round-trip reconstructs the exact same profiler state (a rolling
average can't be un-averaged; counts can always be re-divided).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Hand(Base):
    __tablename__ = "hands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    source: Mapped[str] = mapped_column(String(16))  # "live" | "sim"
    n_players: Mapped[int] = mapped_column(Integer)
    board: Mapped[str] = mapped_column(String(32))  # space-joined card strings, e.g. "Ah Kd Qs"
    pot: Mapped[int] = mapped_column(Integer)
    winners: Mapped[dict] = mapped_column(JSON)  # {seat_str: chips_won}
    showdown: Mapped[dict] = mapped_column(JSON)  # {seat_str: [hole_card_str, hole_card_str]}


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hand_id: Mapped[int] = mapped_column(Integer, index=True)
    seat: Mapped[int] = mapped_column(Integer)
    # Not in the plan's literal column list, but needed to answer "how did the Learning
    # agent's chip return trend over hand count" without re-deriving seat identity per run
    # (a seat's occupant can differ run to run) — see db/repo.py's learning_curve().
    agent_name: Mapped[str] = mapped_column(String(32), index=True)
    street: Mapped[str] = mapped_column(String(8))
    state_key: Mapped[str] = mapped_column(String(64), index=True)
    hole_cards: Mapped[str] = mapped_column(String(8))  # e.g. "Ah Kd"
    action: Mapped[str] = mapped_column(String(8))
    amount: Mapped[int] = mapped_column(Integer)
    equity_at_decision: Mapped[float | None] = mapped_column(Float, nullable=True)
    ev_estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    was_bluff: Mapped[bool] = mapped_column(Boolean, default=False)
    result_chips: Mapped[float] = mapped_column(Float)


class PolicyRow(Base):
    __tablename__ = "policy"

    state_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    action: Mapped[str] = mapped_column(String(8), primary_key=True)
    visit_count: Mapped[int] = mapped_column(Integer)
    total_return: Mapped[float] = mapped_column(Float)
    avg_return: Mapped[float] = mapped_column(Float)


class BluffStatRow(Base):
    __tablename__ = "bluff_stats"

    state_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    attempts: Mapped[int] = mapped_column(Integer)
    successes: Mapped[int] = mapped_column(Integer)
    chips_won: Mapped[float] = mapped_column(Float)
    chips_lost: Mapped[float] = mapped_column(Float)


class OpponentProfileRow(Base):
    __tablename__ = "opponent_profiles"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)  # agent display name
    hands_played: Mapped[int] = mapped_column(Integer)
    vpip_hands: Mapped[int] = mapped_column(Integer)
    pfr_hands: Mapped[int] = mapped_column(Integer)
    bets_raises: Mapped[int] = mapped_column(Integer)
    calls: Mapped[int] = mapped_column(Integer)
    fold_to_raise_opportunities: Mapped[int] = mapped_column(Integer)
    fold_to_raise_folds: Mapped[int] = mapped_column(Integer)


class SimRunRow(Base):
    __tablename__ = "sim_runs"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # matches routes_simulate run_id
    started_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    config: Mapped[dict] = mapped_column(JSON)
    games_played: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="running")
