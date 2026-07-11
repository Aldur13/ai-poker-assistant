"""Integration coverage for the Phase 5 API surface: the "learning" agent_type,
SimulateStartRequest.learning_enabled, and GET /api/stats/learning|opponents."""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _wait_until_done(run_id: str, timeout: float = 20.0) -> dict:
    deadline = time.monotonic() + timeout
    body = None
    while time.monotonic() < deadline:
        resp = client.get(f"/api/simulate/{run_id}")
        body = resp.json()
        if body["status"] != "running":
            return body
        time.sleep(0.1)
    raise AssertionError(f"run {run_id} did not finish within {timeout}s: {body}")


def test_learning_enabled_run_populates_stats_endpoints():
    resp = client.post(
        "/api/simulate/start",
        json={
            "n_players": 3,
            "agent_types": ["learning", "random", "tight_passive"],
            "n_hands": 150,
            "seed": 42,
            "learning_enabled": True,
        },
    )
    assert resp.status_code == 200
    run_id = resp.json()["run_id"]
    body = _wait_until_done(run_id)
    assert body["status"] == "done"
    assert body["hands_played"] == 150

    learning = client.get("/api/stats/learning").json()
    assert learning["states_learned"] > 0
    assert 0.0 <= learning["bluff_success_rate"] <= 1.0
    for state in learning["top_states"]:
        assert state["description"]  # human-readable, non-empty
        assert state["total_visits"] > 0

    opponents = client.get("/api/stats/opponents").json()
    names = {p["name"] for p in opponents["profiles"]}
    assert {"Learning", "Random", "TightPassive"} <= names


def test_learning_agent_type_requires_learning_enabled():
    resp = client.post(
        "/api/simulate/start",
        json={"n_players": 2, "agent_types": ["learning", "random"], "n_hands": 10},
    )
    assert resp.status_code == 422
