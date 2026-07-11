"""Redirects the learning-persistence SQLite DB to a per-test-session temp file before any
test module imports app.db.database (which reads POKER_DB_PATH at import time to build the
default engine) — keeps the test suite from touching/polluting the real backend/poker.db.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

_tmp_dir = tempfile.mkdtemp(prefix="poker-assistant-tests-")
os.environ.setdefault("POKER_DB_PATH", str(Path(_tmp_dir) / "test_poker.db"))
