"""SQLAlchemy engine/session setup for the learning-persistence SQLite database
(backend/poker.db by default). WAL mode + NORMAL synchronous so the sim thread can write
hand batches while the stats API reads concurrently without lock contention.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

# backend/app/db/database.py -> parents[2] == backend/
DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "poker.db"


def _enable_wal(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _set_pragma(dbapi_conn, _) -> None:  # noqa: ANN001 - sqlite3 connection, no public type
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.close()


def create_engine_and_session(db_path: str | Path) -> tuple[Engine, sessionmaker]:
    """Factory so tests can spin up an isolated on-disk SQLite file instead of touching the
    real backend/poker.db. `check_same_thread=False` because the sim runs in a background
    thread distinct from the request thread that may also touch the DB."""
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, future=True
    )
    _enable_wal(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    return engine, session_factory


engine, SessionLocal = create_engine_and_session(
    os.environ.get("POKER_DB_PATH", DEFAULT_DB_PATH)
)


def init_db(bind_engine: Engine | None = None) -> None:
    from .models import Base

    Base.metadata.create_all(bind_engine or engine)


@contextmanager
def session_scope(session_factory: sessionmaker | None = None) -> Iterator[Session]:
    factory = session_factory or SessionLocal
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
