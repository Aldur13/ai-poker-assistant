"""GET /api/stats/learning and /api/stats/opponents — read-only views over the persisted
learning tables in backend/poker.db. Always reads the last persisted snapshot (flushed
every PERSIST_EVERY hands during a learning-enabled run, or at run end) rather than reaching
into a specific in-memory run, so these routes work regardless of which run (if any) is
currently active.
"""
from __future__ import annotations

from fastapi import APIRouter

from ..db import repo
from ..db.database import SessionLocal, init_db
from ..learning.abstraction import describe_state_key
from ..schemas import (
    LearningCurvePoint,
    LearningStatsResponse,
    OpponentProfileSummary,
    OpponentStatsResponse,
    StateSummary,
)

router = APIRouter()


@router.get("/api/stats/learning", response_model=LearningStatsResponse)
def get_learning_stats(agent_name: str = "Learning", max_points: int = 200) -> LearningStatsResponse:
    init_db()
    with SessionLocal() as session:
        curve = repo.learning_curve(session, agent_name=agent_name, max_points=max_points)
        net_chips_total, hands_sampled = repo.net_chips_summary(session, agent_name=agent_name)
        policy = repo.load_policy(session)
        bluff = repo.load_bluff(session)

    return LearningStatsResponse(
        states_learned=policy.states_learned,
        top_states=[
            StateSummary(
                state_key=s["state_key"],
                description=describe_state_key(s["state_key"]),
                total_visits=s["total_visits"],
                actions=s["actions"],
            )
            for s in policy.top_states(20)
        ],
        bluff_success_rate=bluff.overall_success_rate(),
        curve=[LearningCurvePoint(**p) for p in curve],
        net_chips_total=net_chips_total,
        hands_sampled=hands_sampled,
    )


@router.get("/api/stats/opponents", response_model=OpponentStatsResponse)
def get_opponent_stats() -> OpponentStatsResponse:
    init_db()
    with SessionLocal() as session:
        profiler = repo.load_opponents(session)

    return OpponentStatsResponse(
        profiles=[
            OpponentProfileSummary(
                name=p.key,
                hands_played=p.hands_played,
                vpip=p.vpip,
                pfr=p.pfr,
                aggression_factor=p.aggression_factor,
                fold_to_raise=p.fold_to_raise,
                style_label=p.style_label,
            )
            for p in profiler.all_profiles()
        ]
    )
