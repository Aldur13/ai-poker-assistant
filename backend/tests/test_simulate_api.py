"""Integration tests for /api/simulate/* and /ws/simulation/{run_id} via TestClient."""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _start(n_players=3, agent_types=None, n_hands=50, seed=1):
    agent_types = agent_types or ["random", "tight_passive", "loose_aggressive"][:n_players]
    resp = client.post(
        "/api/simulate/start",
        json={"n_players": n_players, "agent_types": agent_types, "n_hands": n_hands, "seed": seed},
    )
    assert resp.status_code == 200
    return resp.json()["run_id"]


def _wait_until_done(run_id: str, timeout: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout
    body = None
    while time.monotonic() < deadline:
        resp = client.get(f"/api/simulate/{run_id}")
        assert resp.status_code == 200
        body = resp.json()
        if body["status"] != "running":
            return body
        time.sleep(0.1)
    raise AssertionError(f"run {run_id} did not finish within {timeout}s: {body}")


def test_start_run_and_poll_snapshot_until_done():
    run_id = _start(n_hands=50)
    body = _wait_until_done(run_id)

    assert body["status"] == "done"
    assert body["hands_played"] == 50
    assert body["hands_per_sec"] > 0
    assert len(body["agents"]) == 3
    for a in body["agents"]:
        assert set(a.keys()) == {"seat", "name", "hands_played", "hands_won", "net_chips", "win_rate", "vpip"}
        assert a["hands_played"] == 50
    assert len(body["recent_hands"]) <= 5
    for h in body["recent_hands"]:
        assert set(h.keys()) == {"hand_number", "board", "pot", "winners"}


def test_start_rejects_mismatched_agent_types_length():
    resp = client.post(
        "/api/simulate/start",
        json={"n_players": 3, "agent_types": ["random", "random"], "n_hands": 10},
    )
    assert resp.status_code == 422


def test_start_rejects_unknown_agent_type():
    resp = client.post(
        "/api/simulate/start",
        json={"n_players": 2, "agent_types": ["random", "nonexistent_style"], "n_hands": 10},
    )
    assert resp.status_code == 422


def test_snapshot_unknown_run_id_404():
    resp = client.get("/api/simulate/does-not-exist")
    assert resp.status_code == 404


def test_stop_unknown_run_id_404():
    resp = client.post("/api/simulate/stop", json={"run_id": "does-not-exist"})
    assert resp.status_code == 404


def test_stop_halts_a_long_run_early():
    run_id = _start(n_hands=1_000_000)
    time.sleep(0.2)  # let a few hands play
    resp = client.post("/api/simulate/stop", json={"run_id": run_id})
    assert resp.status_code == 200
    body = _wait_until_done(run_id)
    assert body["status"] == "stopped"
    assert body["hands_played"] < 1_000_000


def test_websocket_streams_ticks_until_done():
    run_id = _start(n_hands=40)
    with client.websocket_connect(f"/ws/simulation/{run_id}") as ws:
        saw_tick = False
        final_status = None
        for _ in range(200):  # generous bound; loop breaks on terminal status
            msg = ws.receive_json()
            assert msg["type"] == "tick"
            assert "hands_played" in msg
            saw_tick = True
            if msg["status"] in ("done", "stopped"):
                final_status = msg["status"]
                break
        assert saw_tick
        assert final_status == "done"


def test_websocket_unknown_run_id_sends_error_and_closes():
    with client.websocket_connect("/ws/simulation/does-not-exist") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "error"
