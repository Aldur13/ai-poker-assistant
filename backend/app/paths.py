"""Frozen-aware filesystem roots shared by app/db/database.py and app/main.py.

Two roots matter once this app ships as a PyInstaller onefile exe:
- data_dir(): writable location for poker.db. Next to the exe when frozen (so user data
  survives app updates and isn't buried in PyInstaller's temp extraction dir); backend/ in
  dev mode (unchanged from before).
- bundle_dir(): read-only bundled assets (poker.pretrained.db, the built frontend).
  `sys._MEIPASS` when frozen (PyInstaller onefile's per-run temp extraction dir); backend/
  in dev mode (unchanged from before).
"""
from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def data_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    # backend/app/paths.py -> parents[1] == backend/
    return Path(__file__).resolve().parents[1]


def bundle_dir() -> Path:
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parents[1]
