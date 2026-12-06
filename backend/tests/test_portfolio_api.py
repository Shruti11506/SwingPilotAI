"""Phase 8 API: routing, the accounting flow and the failure contract.

Runs against the real service over a fresh in-memory store with an offline price
provider, so there is no network and no database. Each client gets its own store
so tests do not leak state into one another.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.portfolio import get_portfolio_service
from app.main import create_app
from app.services.portfolio_service import PortfolioService
from app.services.portfolio_store import MemoryStore


class _OfflineProvider:
    def fetch_many(self, symbols, period=None):
        raise RuntimeError("offline test provider")


def build_client() -> TestClient:
    service = PortfolioService(store=MemoryStore(), provider=_OfflineProvider())
    app = create_app()
    app.dependency_overrides[get_portfolio_service] = lambda: service
    return TestClient(app)


@pytest.fixture
def client():
    with build_client() as c:
        yield c


# --------------------------- routing -------------------------------------- #
@pytest.mark.parametrize("path", [
    "/api/v1/portfolio/capabilities",
    "/api/v1/portfolio/overview",
    "/api/v1/portfolio/capital",
    "/api/v1/portfolio/ledger",
    "/api/v1/portfolio/positions",
    "/api/v1/portfolio/closed",
    "/api/v1/portfolio/analytics",
    "/api/v1/portfolio/equity-history",
    "/api/v1/portfolio/reconcile",
    "/api/v1/portfolio/context",
])
def test_every_get_route_answers(client, path):
    r = client.get(path)
    assert r.status_code == 200, f"{path} -> {r.status_code} {r.text[:200]}"


def test_capabilities_publishes_scope(client):
    body = client.get("/api/v1/portfolio/capabilities").json()
    assert len(body["lifecycle_states"]) == 8
    assert "TRADE_ENTRY" in body["ledger_kinds"]
    assert any("Phase 9" in x for x in body["not_implemented"])
    assert any("never without explicit authorisation" in x for x in body["not_implemented"])


# --------------------------- accounting flow ------------------------------ #
def test_deposit_open_exit_flow(client):
    assert client.post("/api/v1/portfolio/deposit", json={"amount": 100000}).status_code == 200
    opened = client.post("/api/v1/portfolio/positions/open", json={
        "symbol": "ABC.NS", "quantity": 10, "entry_price": 250,
        "stop_loss": 240, "target1": 280, "sector": "IT"}).json()
    pid = opened["position_id"]
    assert opened["recorded_as"] == "manual"

    cap = client.get("/api/v1/portfolio/capital").json()
    assert cap["invested_capital"] == 2500.0
    assert cap["available_cash"] < 100000

    ex = client.post(f"/api/v1/portfolio/positions/{pid}/exit",
                     json={"quantity": 4, "exit_price": 270, "reason": "target1"}).json()
    assert ex["new_status"] == "PARTIALLY_EXITED" or ex["new_status"] == "TARGET_REACHED"

    detail = client.get(f"/api/v1/portfolio/positions/{pid}").json()
    assert detail["position"]["remaining_quantity"] == 6


def test_reconcile_is_balanced_after_a_flow(client):
    client.post("/api/v1/portfolio/deposit", json={"amount": 50000})
    client.post("/api/v1/portfolio/positions/open",
                json={"symbol": "X.NS", "quantity": 5, "entry_price": 400})
    rec = client.get("/api/v1/portfolio/reconcile").json()
    assert rec["ok"] is True
    assert rec["cash_difference"] == 0.0


def test_stop_update_and_history(client):
    client.post("/api/v1/portfolio/deposit", json={"amount": 100000})
    pid = client.post("/api/v1/portfolio/positions/open",
                      json={"symbol": "ABC.NS", "quantity": 10, "entry_price": 250,
                            "stop_loss": 240}).json()["position_id"]
    body = client.put(f"/api/v1/portfolio/positions/{pid}/stop",
                      json={"new_stop": 248}).json()
    assert body["position"]["stop_loss"] == 248.0
    assert any(h["new_level"] == 248.0 for h in body["stop_history"])


def test_journal_round_trips(client):
    client.post("/api/v1/portfolio/deposit", json={"amount": 100000})
    pid = client.post("/api/v1/portfolio/positions/open",
                      json={"symbol": "ABC.NS", "quantity": 10, "entry_price": 250}).json()["position_id"]
    client.put(f"/api/v1/portfolio/positions/{pid}/journal",
               json={"thesis": "breakout", "lessons": "wait for volume"})
    j = client.get(f"/api/v1/portfolio/positions/{pid}/journal").json()
    assert j["thesis"] == "breakout" and j["lessons"] == "wait for volume"


# --------------------------- validation & failure ------------------------- #
def test_a_negative_deposit_is_rejected(client):
    assert client.post("/api/v1/portfolio/deposit", json={"amount": -10}).status_code == 422


def test_overwithdrawal_is_a_400_with_reason(client):
    client.post("/api/v1/portfolio/deposit", json={"amount": 100})
    r = client.post("/api/v1/portfolio/withdraw", json={"amount": 100000})
    assert r.status_code == 400
    assert "available cash" in r.json()["detail"]


def test_overselling_is_a_400(client):
    client.post("/api/v1/portfolio/deposit", json={"amount": 100000})
    pid = client.post("/api/v1/portfolio/positions/open",
                      json={"symbol": "ABC.NS", "quantity": 10, "entry_price": 250}).json()["position_id"]
    r = client.post(f"/api/v1/portfolio/positions/{pid}/exit",
                    json={"quantity": 99, "exit_price": 270})
    assert r.status_code == 400
    assert "share" in r.json()["detail"]


def test_open_from_plan_needs_confirmation(client):
    r = client.post("/api/v1/portfolio/positions/open-from-plan",
                    json={"symbol": "ABC.NS", "actual_entry_price": 250, "quantity": 10, "confirm": False})
    assert r.status_code == 400
    assert "confirmation" in r.json()["detail"].lower()


def test_exit_on_a_missing_position_is_a_400(client):
    r = client.post("/api/v1/portfolio/positions/999/exit",
                    json={"quantity": 1, "exit_price": 100})
    assert r.status_code == 400


# --------------------------- integration ---------------------------------- #
def test_earlier_phases_answer_alongside_phase_eight(client):
    for path in (
        "/api/v1/health", "/api/v1/meta", "/api/v1/technical/capabilities",
        "/api/v1/decision/capabilities", "/api/v1/risk/capabilities",
    ):
        assert client.get(path).status_code == 200, path


def test_meta_reports_phase_eight_as_implemented(client):
    phases = client.get("/api/v1/meta").json()["phases"]
    implemented = [p["number"] for p in phases if p["status"] == "implemented"]
    assert implemented == [1, 2, 3, 4, 5, 6, 7, 8]
