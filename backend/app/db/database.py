"""SQLAlchemy engine/session setup for the learning-persistence SQLite database
(backend/poker.db by default). WAL mode + NORMAL synchronous so the sim thread can write
hand batches while the stats API reads concurrently without lock contention.
"""
from __future__ import annotations

import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .. import paths

# Writable: next to the exe when frozen (PyInstaller), backend/ in dev mode.
DEFAULT_DB_PATH = paths.data_dir() / "poker.db"

# Shipped demo asset (committed to git, unlike poker.db itself) — see scripts/pretrain.py.
# Read-only bundled asset: sys._MEIPASS when frozen, backend/ in dev mode.
PRETRAINED_DB_PATH = paths.bundle_dir() / "poker.pretrained.db"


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


def _seed_from_pretrained_if_absent() -> None:
    """First-run convenience: if the real poker.db doesn't exist yet and the shipped
    poker.pretrained.db demo asset does, copy it into place so the app starts with an
    already-trained policy table instead of a cold one. Only applies to the default path —
    an explicit POKER_DB_PATH (tests, or an operator's own override) is left untouched."""
    if DEFAULT_DB_PATH.exists() or not PRETRAINED_DB_PATH.is_file():
        return
    shutil.copy2(PRETRAINED_DB_PATH, DEFAULT_DB_PATH)


_env_db_path = os.environ.get("POKER_DB_PATH")
if _env_db_path is None:
    _seed_from_pretrained_if_absent()

engine, SessionLocal = create_engine_and_session(_env_db_path or DEFAULT_DB_PATH)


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
