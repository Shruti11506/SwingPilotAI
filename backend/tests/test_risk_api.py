"""Phase 7 API: routing, validation and the risk-override contract.

The risk engines are pure Python and need no provider, so these routes run
against the real RiskService with no database (persistence degrades to
unavailable). No network, no DB.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as c:
        yield c


CLEAN = {
    "symbol": "ABC.NS", "entry_price": 250, "stop_loss": 240,
    "target1": 280, "target2": 300, "sector": "IT",
    "risk_reward": 3.0, "opportunity_score": 88, "decision": "STRONG_CANDIDATE",
}
POOR_RR = {**CLEAN, "target1": 253, "target2": 255, "risk_reward": 0.3}


# --------------------------------------------------------------------------- #
# Every route answers
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("path", [
    "/api/v1/risk/capabilities",
    "/api/v1/risk/profile",
    "/api/v1/risk/portfolio",
    "/api/v1/risk/loss-limits",
    "/api/v1/risk/drawdown",
    "/api/v1/risk/stress",
])
def test_every_get_route_answers(client, path):
    r = client.get(path)
    assert r.status_code == 200, f"{path} -> {r.status_code} {r.text[:200]}"


def test_capabilities_publishes_the_rules(client):
    body = client.get("/api/v1/risk/capabilities").json()
    assert set(body["verdicts"]) == {
        "APPROVED", "APPROVED_REDUCED_SIZE", "WARNING", "REJECTED", "BLOCKED_BY_RISK_LIMIT",
    }
    assert set(body["presets"]) == {"conservative", "moderate", "aggressive", "custom"}
    assert "profit" in body["note"].lower()
    assert any("Phase 8" in item for item in body["not_implemented"])
    assert any("authorisation" in item for item in body["not_implemented"])
    assert "persistence_available" in body


def test_the_size_route_prices_a_proposal(client):
    body = client.post("/api/v1/risk/size", json=CLEAN).json()
    assert body["final_quantity"] > 0
    assert body["limiting_constraint"]


# --------------------------------------------------------------------------- #
# The risk-override contract (the core Phase 7 guarantee)
# --------------------------------------------------------------------------- #
def test_the_assess_route_approves_a_clean_setup(client):
    body = client.post("/api/v1/risk/assess", json=CLEAN).json()
    assert body["verdict"] in ("APPROVED", "APPROVED_REDUCED_SIZE")
    assert body["approved_quantity"] > 0
    assert "profit" in body["notice"].lower()


def test_the_assess_route_overrides_phase6_on_poor_risk_reward(client):
    body = client.post("/api/v1/risk/assess", json=POOR_RR).json()
    assert body["verdict"] == "REJECTED"
    assert body["phase6_decision"] == "STRONG_CANDIDATE"   # Phase 6 liked it
    assert body["blocking_reasons"]


def test_the_allocate_route_ranks_candidates(client):
    payload = {"proposals": [
        CLEAN,
        {**CLEAN, "symbol": "XYZ.NS", "sector": "BANK", "opportunity_score": 60},
    ]}
    body = client.post("/api/v1/risk/allocate", json=payload).json()
    assert "allocations" in body
    assert body["cash_retained"] >= 0


# --------------------------------------------------------------------------- #
# Profile updates
# --------------------------------------------------------------------------- #
def test_switching_preset_changes_the_profile(client):
    body = client.put("/api/v1/risk/profile", json={"preset": "conservative"}).json()
    assert body["preset"] == "conservative"


def test_an_out_of_range_profile_value_is_rejected(client):
    r = client.put("/api/v1/risk/profile", json={"max_risk_per_trade_pct": 999})
    assert r.status_code in (400, 422)


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def test_a_non_positive_entry_is_rejected(client):
    r = client.post("/api/v1/risk/size", json={**CLEAN, "entry_price": 0})
    assert r.status_code == 422


def test_an_empty_allocation_list_is_rejected(client):
    assert client.post("/api/v1/risk/allocate", json={"proposals": []}).status_code == 422


def test_stress_rejects_an_impossible_shock(client):
    assert client.get("/api/v1/risk/stress?shock_pct=0").status_code == 422
    assert client.get("/api/v1/risk/stress?shock_pct=200").status_code == 422


# --------------------------------------------------------------------------- #
# Integration: earlier phases still answer
# --------------------------------------------------------------------------- #
def test_earlier_phases_answer_alongside_phase_seven(client):
    for path in (
        "/api/v1/health", "/api/v1/meta", "/api/v1/technical/capabilities",
        "/api/v1/fundamentals/providers", "/api/v1/news/sectors",
        "/api/v1/research/ai-status", "/api/v1/decision/capabilities",
    ):
        assert client.get(path).status_code == 200, path


def test_meta_reports_phase_seven_as_implemented(client):
    phases = client.get("/api/v1/meta").json()["phases"]
    implemented = [p["number"] for p in phases if p["status"] == "implemented"]
    assert implemented == [1, 2, 3, 4, 5, 6, 7]
