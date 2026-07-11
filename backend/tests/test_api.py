"""Integration tests for the FastAPI routes via httpx TestClient."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _base_payload(**overrides):
    payload = {
        "hole_cards": ["As", "Ks"],
        "board": ["Qs", "Td", "3c"],
        "n_players": 3,
        "pot": 100,
        "to_call": 20,
        "iterations": 1500,
    }
    payload.update(overrides)
    return payload


def test_analyze_happy_path_brief_example():
    # Hero AsKs vs flop QsTd3c, per the brief. Note: this flop has only one spade (Qs),
    # so a true 4-card flush draw is mathematically impossible here regardless of hero's
    # suits — the actual draws on this board are a gutshot (needs J) plus two overcards.
    resp = client.post("/api/analyze", json=_base_payload())
    assert resp.status_code == 200
    body = resp.json()

    assert 0 <= body["win_pct"] <= 100
    assert 0 <= body["equity_pct"] <= 100
    assert body["recommendation"] in ("FOLD", "CHECK", "CALL", "RAISE")

    draw_names = {d["name"] for d in body["draws"]}
    assert "Gutshot Straight Draw" in draw_names
    assert any(name.startswith("Overcard") for name in draw_names)
    assert body["outs"] > 0

    assert body["ev_by_action"]["FOLD"] == 0.0
    assert body["ev_by_action"]["CALL"] is not None
    assert body["ev_by_action"]["CHECK"] is None  # facing a bet, CHECK illegal

    assert len(body["explanation"]) > 0
    assert body["pot_odds"] == 20 / 120


def test_analyze_duplicate_card_across_hole_and_board_rejected():
    resp = client.post("/api/analyze", json=_base_payload(hole_cards=["As", "Ks"], board=["As", "Td", "3c"]))
    assert resp.status_code == 422
    assert "duplicate" in resp.json()["detail"].lower()


def test_analyze_duplicate_card_within_hole_rejected():
    resp = client.post("/api/analyze", json=_base_payload(hole_cards=["As", "As"], board=[]))
    assert resp.status_code == 422


def test_analyze_bad_card_string_rejected():
    resp = client.post("/api/analyze", json=_base_payload(hole_cards=["Zz", "Ks"]))
    assert resp.status_code == 422


def test_analyze_position_out_of_range_rejected():
    resp = client.post("/api/analyze", json=_base_payload(n_players=3, position=5))
    assert resp.status_code == 422


def test_analyze_bad_board_length_rejected():
    resp = client.post("/api/analyze", json=_base_payload(board=["Qs", "Td"]))  # 2 cards illegal
    assert resp.status_code == 422


def test_analyze_facing_no_bet_allows_check_not_call():
    resp = client.post("/api/analyze", json=_base_payload(to_call=0))
    assert resp.status_code == 200
    body = resp.json()
    assert body["ev_by_action"]["CHECK"] is not None
    assert body["ev_by_action"]["CALL"] is None
    assert body["pot_odds"] is None


def test_analyze_facing_bet_allows_call_not_check():
    resp = client.post("/api/analyze", json=_base_payload(to_call=20))
    assert resp.status_code == 200
    body = resp.json()
    assert body["ev_by_action"]["CALL"] is not None
    assert body["ev_by_action"]["CHECK"] is None


def test_analyze_preflop_no_board():
    resp = client.post("/api/analyze", json=_base_payload(board=[], to_call=0))
    assert resp.status_code == 200
    body = resp.json()
    assert body["draws"] == []
    assert body["outs"] == 0
    assert "AKs" in body["hand_strength"]


def test_analyze_with_opponent_profile():
    resp = client.post(
        "/api/analyze",
        json=_base_payload(opponent_profile={"style_label": "tight", "fold_to_raise": 0.6}),
    )
    assert resp.status_code == 200


def test_deck_track_basic():
    resp = client.post("/api/deck/track", json={"known_cards": ["Ks", "Kd", "Kc"]})
    assert resp.status_code == 200
    body = resp.json()
    assert body["remaining_count"] == 49
    assert body["rank_counts"]["K"] == 1
    assert body["suit_counts"]["s"] == 12
    assert any("King" in n for n in body["notes"])


def test_deck_track_all_four_of_a_rank_visible():
    resp = client.post("/api/deck/track", json={"known_cards": ["As", "Ah", "Ad", "Ac"]})
    assert resp.status_code == 200
    body = resp.json()
    assert body["rank_counts"]["A"] == 0
    assert any("no pocket Aces remain" in n for n in body["notes"])


def test_deck_track_duplicate_rejected():
    resp = client.post("/api/deck/track", json={"known_cards": ["As", "As"]})
    assert resp.status_code == 422
