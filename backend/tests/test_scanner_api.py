"""Scanner and universe API, driven by fixtures - no network, no database."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.scanner import get_scanner_service
from app.api.v1.endpoints.universe import get_universe_service
from app.core.market_config import BROAD_INDICES
from app.data.universe import Constituent, Universe
from app.main import create_app
from app.services.scanner_service import ScannerService
from app.services.universe_service import PersistenceUnavailable, UniverseService
from tests.fixtures.market import (
    EmptyProvider,
    FakeProvider,
    make_series,
    surging_volumes,
    trending,
)

BENCH = BROAD_INDICES[0].symbol
SYMBOLS = ["LEADER", "STEADY", "LAGGARD", "PENNY"]


def _series():
    data = {BENCH: make_series(BENCH, trending(n=300, drift=0.0008), "NIFTY 50")}
    data["LEADER.NS"] = make_series("LEADER.NS", trending(n=300, drift=0.004), "Leader Ltd",
                                    volumes=surging_volumes(300, 2_000_000, 2.5))
    data["STEADY.NS"] = make_series("STEADY.NS", trending(n=300, drift=0.002), "Steady Ltd")
    data["LAGGARD.NS"] = make_series("LAGGARD.NS", trending(n=300, drift=-0.003), "Laggard Ltd")
    data["PENNY.NS"] = make_series("PENNY.NS", [4.0 + i * 0.001 for i in range(300)], "Penny Ltd")
    return data


class FakeUniverseService(UniverseService):
    """Serves a fixture universe; persistence still reports as unavailable."""

    def get_universe(self, key: str) -> Universe:
        if key not in ("nifty50", "nifty100", "nifty200", "nifty500"):
            raise ValueError(f"Unsupported universe '{key}'.")
        return Universe(
            symbols=list(SYMBOLS),
            name=f"TEST {key.upper()}",
            source="fixture",
            as_of=date(2026, 11, 1),
            is_fallback=False,
            key=key,
            constituents=[
                Constituent(symbol=s, name=f"{s.title()} Ltd", industry="Testing")
                for s in SYMBOLS
            ],
        )

    def list_marks(self):
        return {}


def _client(provider=None):
    app = create_app()
    universe_service = FakeUniverseService()
    app.dependency_overrides[get_universe_service] = lambda: universe_service
    app.dependency_overrides[get_scanner_service] = lambda: ScannerService(
        provider=provider or FakeProvider(_series()), universe_service=universe_service
    )
    return TestClient(app)


@pytest.fixture()
def client():
    with _client() as c:
        yield c


# --- universe ---------------------------------------------------------------
def test_universes_list_supported_and_unsupported(client):
    body = client.get("/api/v1/universe").json()
    keys = [u["key"] for u in body["available"]]
    assert "nifty50" in keys and "nifty500" in keys
    # F&O is honestly declared unsupported rather than silently missing.
    assert any(u["key"] == "fno" for u in body["unsupported"])
    assert all(u["reason"] for u in body["unsupported"])


def test_universe_detail_lists_constituents(client):
    body = client.get("/api/v1/universe/nifty100").json()
    assert body["size"] == len(SYMBOLS)
    assert body["constituents"][0]["symbol"] in SYMBOLS
    assert body["is_fallback"] is False


def test_unknown_universe_is_404(client):
    assert client.get("/api/v1/universe/fno").status_code == 404


def test_search_matches_symbol_and_company_name(client):
    assert client.get("/api/v1/universe/search?q=lead").json()[0]["symbol"] == "LEADER"
    assert client.get("/api/v1/universe/search?q=steady ltd").json()[0]["symbol"] == "STEADY"


def test_search_requires_a_query(client):
    assert client.get("/api/v1/universe/search?q=").status_code == 422


def test_watchlists_report_persistence_is_unavailable_without_a_database(client):
    response = client.get("/api/v1/universe/watchlists/all")
    assert response.status_code == 503
    assert "DATABASE_URL" in response.json()["detail"]


# --- scanner ----------------------------------------------------------------
def test_profiles_are_listed_with_weights_and_caveats(client):
    profiles = client.get("/api/v1/scanner/profiles").json()
    keys = {p["key"] for p in profiles}
    assert {"momentum_breakout", "pullback", "relative_strength",
            "volume_expansion", "low_risk", "custom"} <= keys
    presets = [p for p in profiles if p["key"] != "custom"]
    for profile in presets:
        assert round(sum(profile["weights"].values()), 6) == 1.0
        assert profile["caveat"]


def test_custom_criteria_are_advertised(client):
    body = client.get("/api/v1/scanner/custom-criteria").json()
    assert body["criteria"]
    assert all("key" in c and "type" in c for c in body["criteria"])


def test_scan_returns_ranked_candidates_with_explanations(client):
    body = client.post(
        "/api/v1/scanner/scan",
        json={"universe": "nifty100", "profile": "relative_strength", "persist": False},
    ).json()
    assert body["status"] in ("completed", "partial")
    assert body["candidates"]
    first = body["candidates"][0]
    assert first["rank"] == 1
    assert first["score"]["total"] is not None
    assert first["score"]["components"]
    assert first["criteria"]
    assert body["score_disclaimer"]
    assert "probability" in body["score_disclaimer"].lower()


def test_scan_accounts_for_every_symbol(client):
    body = client.post(
        "/api/v1/scanner/scan", json={"universe": "nifty100", "persist": False}
    ).json()
    assert body["passed"] + body["rejected"] == len(SYMBOLS)
    for rejection in body["rejections"]:
        assert rejection["reason"]
        assert rejection["code"]


def test_scan_reports_delayed_data_and_session_date(client):
    body = client.post("/api/v1/scanner/scan", json={"persist": False}).json()
    assert body["delayed"] is True
    assert body["data_as_of"] is not None


def test_eligibility_overrides_change_the_outcome(client):
    strict = client.post(
        "/api/v1/scanner/scan",
        json={"persist": False, "eligibility": {"min_avg_traded_value": 10_000_000_000}},
    ).json()
    assert strict["passed"] == 0
    assert any(r["code"] == "insufficient_traded_value" for r in strict["rejections"])


def test_custom_scan_requires_criteria(client):
    response = client.post(
        "/api/v1/scanner/scan", json={"profile": "custom", "persist": False}
    )
    assert response.status_code == 400
    assert "criterion" in response.json()["detail"]


def test_custom_scan_runs_with_criteria(client):
    body = client.post(
        "/api/v1/scanner/scan",
        json={"profile": "custom", "persist": False, "custom": {"price_above_ema50": True}},
    ).json()
    assert body["profile_key"] == "custom"


def test_invalid_request_is_rejected_by_validation(client):
    assert client.post("/api/v1/scanner/scan", json={"limit": 0}).status_code == 422
    assert client.post(
        "/api/v1/scanner/scan", json={"custom": {"rsi_min": 500}}
    ).status_code == 422


def test_unknown_profile_is_400(client):
    response = client.post("/api/v1/scanner/scan", json={"profile": "nope", "persist": False})
    assert response.status_code == 400


def test_provider_failure_does_not_claim_success():
    with _client(provider=EmptyProvider()) as c:
        body = c.post("/api/v1/scanner/scan", json={"persist": False}).json()
    assert body["status"] in ("partial", "failed")
    assert body["passed"] == 0
    assert body["candidates"] == []


def test_score_method_is_documented(client):
    body = client.get("/api/v1/scanner/score-method").json()
    assert body["disclaimer"]
    assert body["components"]
    assert body["profiles"]


def test_history_is_empty_without_a_database(client):
    assert client.get("/api/v1/scanner/history").json() == []
    assert client.get("/api/v1/scanner/history/1").status_code == 404


def test_earlier_phases_still_work(client):
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/meta").status_code == 200
    assert client.get("/api/v1/market/sources").status_code == 200
