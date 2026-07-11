"""Single-process launcher for packaging/demo mode: starts uvicorn serving the FastAPI app
(which serves the built frontend from frontend/dist when present — see app/main.py) and
opens the default browser at http://127.0.0.1:8000.

This is the intended PyInstaller entry point; kept dependency-light — stdlib `webbrowser` +
`uvicorn` only, no extra packages — on purpose.

Usage (after `npm run build` in frontend/):
    backend\\.venv\\Scripts\\python.exe run_app.py

Note: uvicorn.run() is given the imported `app` object rather than the "app.main:app"
import-string form. The string form re-imports the module by name at runtime, which
PyInstaller's static analysis can't see coming (it only bundles what it can trace from real
`import` statements) and would silently 404 everything in a frozen exe. Importing directly
makes `app.main` (and everything it imports transitively) a normal, traceable import.
"""
from __future__ import annotations

import threading
import webbrowser

import uvicorn

from app.main import app

HOST = "127.0.0.1"
PORT = 8000
URL = f"http://{HOST}:{PORT}"


def _open_browser() -> None:
    webbrowser.open(URL)


def main() -> None:
    # Fire-and-forget after a short delay so the browser doesn't race uvicorn's startup.
    threading.Timer(1.0, _open_browser).start()
    uvicorn.run(app, host=HOST, port=PORT)


if __name__ == "__main__":
    main()
