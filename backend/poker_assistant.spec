# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the single-file Windows packaging of the AI Texas Hold'em Poker
Assistant. Build with (from backend/, venv active):

    pyinstaller poker_assistant.spec

or via scripts/build_exe.ps1, which also runs `npm run build` first. Output exe lands in
backend/dist/PokerAIAssistant.exe (dist/ and build/ are gitignored — only this spec, the
build script, and the frozen-aware app code are committed).

Entry point is run_app.py (imports app.main:app directly rather than passing an
"app.main:app" string to uvicorn.run — see the comment there for why that matters for a
frozen build). Bundled read-only assets are extracted at runtime under sys._MEIPASS:
  - frontend/dist  -> static/   (served as the SPA by app/main.py's _resolve_static_dir)
  - poker.pretrained.db -> .    (seed DB copied next to the exe on first run — see
    app/db/database.py / app/paths.py)
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = []

# uvicorn resolves its logging config, event loop, and protocol implementations via
# dynamic imports (uvicorn.loops.auto, uvicorn.protocols.http.auto, etc.) that PyInstaller's
# static bytecode analysis cannot trace — collect_all pulls in uvicorn's full submodule tree
# plus its non-code data (e.g. logging config), and the explicit hiddenimports below are a
# belt-and-suspenders list of the specific ones known to bite frozen uvicorn builds.
tmp_ret = collect_all("uvicorn")
datas += tmp_ret[0]
binaries += tmp_ret[1]
hiddenimports += tmp_ret[2]

hiddenimports += [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.wsproto_impl",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    # SQLAlchemy's SQLite dialect is looked up by name ("sqlite") at engine-creation time
    # rather than imported directly by app code, so it needs the same treatment.
    "sqlalchemy.dialects.sqlite",
    "sqlalchemy.dialects.sqlite.pysqlite",
]

datas += [
    (str(Path(SPECPATH) / ".." / "frontend" / "dist"), "static"),
    (str(Path(SPECPATH) / "poker.pretrained.db"), "."),
]

a = Analysis(
    ["run_app.py"],
    pathex=[SPECPATH],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="PokerAIAssistant",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
