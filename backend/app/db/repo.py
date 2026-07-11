"""Repository layer: bulk hand-history inserts (batched, not per-decision) and full-snapshot
save/load for the learning tables (policy / bluff_stats / opponent_profiles), plus sim_runs
bookkeeping and the learning-curve query behind GET /api/stats/learning.

Policy/bluff/opponent tables are small enough (a few thousand rows at hackathon scale)
that "delete everything, bulk-insert the current in-memory snapshot" is simpler and plenty
fast versus row-by-row upserts — these saves happen every K hands, not per decision.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..learning.bluff import BluffTracker
from ..learning.opponents import OpponentProfiler
from ..learning.policy import PolicyTable
from ..learning.trainer import replay_decisions
from .models import BluffStatRow, Decision, Hand, OpponentProfileRow, PolicyRow, SimRunRow

if TYPE_CHECKING:
    from ..sim.game import HandRecord


def bulk_insert_hands(
    session: Session,
    records: list["HandRecord"],
    source: str = "sim",
    seat_names: dict[int, str] | None = None,
) -> None:
    """Batch-insert a chunk of completed hands + their per-decision logs. Called every K
    hands from the sim thread, not per-decision — SQLite writes are comparatively slow and
    the hot path must stay fast. Reuses learning.trainer.replay_decisions for accurate
    state_key/was_bluff columns instead of re-deriving that bookkeeping here."""
    if not records:
        return
    names = seat_names or {}
    for record in records:
        hand = Hand(
            source=source,
            n_players=len(record.starting_stacks),
            board=" ".join(str(c) for c in record.board),
            pot=sum(record.winners.values()),
            winners={str(s): amt for s, amt in record.winners.items()},
            showdown={str(s): [str(c) for c in cards] for s, cards in record.hole_cards.items()},
        )
        session.add(hand)
        session.flush()  # populate hand.id for the decisions' FK
        for df in replay_decisions(record):
            d = df.entry
            session.add(
                Decision(
                    hand_id=hand.id,
                    seat=d.seat,
                    agent_name=names.get(d.seat, f"seat{d.seat}"),
                    street=d.street,
                    state_key=df.state_key,
                    hole_cards=" ".join(str(c) for c in record.hole_cards[d.seat]),
                    action=d.action,
                    amount=d.amount,
                    equity_at_decision=d.equity_snapshot,
                    ev_estimate=None,
                    was_bluff=df.is_bluff,
                    result_chips=float(record.net_chips.get(d.seat, 0)),
                )
            )
    session.commit()


def save_policy(session: Session, policy: PolicyTable) -> None:
    session.execute(delete(PolicyRow))
    session.bulk_insert_mappings(
        PolicyRow,
        [
            {"state_key": sk, "action": a, "visit_count": v, "total_return": tr, "avg_return": ar}
            for sk, a, v, tr, ar in policy.to_rows()
        ],
    )
    session.commit()


def load_policy(session: Session) -> PolicyTable:
    rows = session.execute(select(PolicyRow)).scalars().all()
    return PolicyTable.from_rows(
        (r.state_key, r.action, r.visit_count, r.total_return, r.avg_return) for r in rows
    )


def save_bluff(session: Session, bluff: BluffTracker) -> None:
    session.execute(delete(BluffStatRow))
    session.bulk_insert_mappings(
        BluffStatRow,
        [
            {"state_key": sk, "attempts": a, "successes": s, "chips_won": cw, "chips_lost": cl}
            for sk, a, s, cw, cl in bluff.to_rows()
        ],
    )
    session.commit()


def load_bluff(session: Session) -> BluffTracker:
    rows = session.execute(select(BluffStatRow)).scalars().all()
    return BluffTracker.from_rows(
        (r.state_key, r.attempts, r.successes, r.chips_won, r.chips_lost) for r in rows
    )


def save_opponents(session: Session, profiler: OpponentProfiler) -> None:
    session.execute(delete(OpponentProfileRow))
    session.bulk_insert_mappings(
        OpponentProfileRow,
        [
            {
                "key": key,
                "hands_played": hp,
                "vpip_hands": vh,
                "pfr_hands": ph,
                "bets_raises": br,
                "calls": c,
                "fold_to_raise_opportunities": fo,
                "fold_to_raise_folds": ff,
            }
            for key, hp, vh, ph, br, c, fo, ff in profiler.to_rows()
        ],
    )
    session.commit()


def load_opponents(session: Session) -> OpponentProfiler:
    rows = session.execute(select(OpponentProfileRow)).scalars().all()
    return OpponentProfiler.from_rows(
        (
            r.key,
            r.hands_played,
            r.vpip_hands,
            r.pfr_hands,
            r.bets_raises,
            r.calls,
            r.fold_to_raise_opportunities,
            r.fold_to_raise_folds,
        )
        for r in rows
    )


def create_sim_run(session: Session, run_id: str, config: dict) -> None:
    session.merge(SimRunRow(id=run_id, config=config, games_played=0, status="running"))
    session.commit()


def update_sim_run(session: Session, run_id: str, games_played: int, status: str) -> None:
    row = session.get(SimRunRow, run_id)
    if row is None:
        return
    row.games_played = games_played
    row.status = status
    session.commit()


def learning_curve(
    session: Session, agent_name: str = "Learning", max_points: int = 200
) -> list[dict]:
    """Per-hand net chip return + win flag for `agent_name`, in play order, downsampled into
    at most `max_points` buckets reporting both a running cumulative average (the "learning
    curve" proper — should trend up as training accumulates) and a windowed average (recent
    performance within that bucket). A seat that wins a hand uncontested without ever having
    to act leaves no decision row and is skipped — a small, documented sampling gap that
    only affects hands with zero voluntary actions from this agent.

    Joins Decision -> Hand directly (rather than a separate `Hand.id.in_(hand_ids)` lookup)
    so this doesn't blow past SQLite's ~32k bound-parameter ceiling once the demo DB has tens
    of thousands of hands — a real failure hit while building the pretrained demo asset.
    """
    rows = session.execute(
        select(Decision.hand_id, Decision.seat, Decision.result_chips, Hand.winners)
        .join(Hand, Hand.id == Decision.hand_id)
        .where(Decision.agent_name == agent_name)
        .order_by(Decision.hand_id)
    ).all()
    if not rows:
        return []

    per_hand: dict[int, tuple[float, bool]] = {}
    for hand_id, seat, result_chips, winners in rows:
        per_hand.setdefault(hand_id, (result_chips, str(seat) in winners))  # one row per hand is enough

    points = [
        {"hand_id": hand_id, "net_chips": chips, "won": won}
        for hand_id, (chips, won) in sorted(per_hand.items())
    ]
    return _downsample(points, max_points)


def net_chips_summary(session: Session, agent_name: str = "Learning") -> tuple[float, int]:
    """Exact (not downsampled) total net chips and hand count sampled for `agent_name`,
    using the same one-row-per-hand dedup as learning_curve() — kept as a separate query
    so learning_curve()'s bucketed points don't need to also carry the un-downsampled
    total."""
    rows = session.execute(
        select(Decision.hand_id, Decision.result_chips)
        .where(Decision.agent_name == agent_name)
        .order_by(Decision.hand_id)
    ).all()
    per_hand: dict[int, float] = {}
    for hand_id, result_chips in rows:
        per_hand.setdefault(hand_id, result_chips)
    return sum(per_hand.values()), len(per_hand)


def _downsample(points: list[dict], max_points: int) -> list[dict]:
    bucket_size = 1 if len(points) <= max_points else math.ceil(len(points) / max_points)
    out = []
    cum_return, cum_wins, n = 0.0, 0, 0
    for i in range(0, len(points), bucket_size):
        chunk = points[i : i + bucket_size]
        for p in chunk:
            cum_return += p["net_chips"]
            cum_wins += 1 if p["won"] else 0
            n += 1
        out.append(
            {
                "hand_number": chunk[-1]["hand_id"],
                "avg_return_cumulative": cum_return / n,
                "win_rate_cumulative": cum_wins / n,
                "avg_return_window": sum(p["net_chips"] for p in chunk) / len(chunk),
                "win_rate_window": sum(1 for p in chunk if p["won"]) / len(chunk),
            }
        )
    return out
