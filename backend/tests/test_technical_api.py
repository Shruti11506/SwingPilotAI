"""Technical Analysis API, driven by fixtures. No network, no database."""

import math
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.technical import get_technical_service
from app.core.market_config import BENCHMARK_KEY, BROAD_INDICES
from app.main import create_app
from app.services.technical_service import TechnicalService
from tests.fixtures.market import EmptyProvider, FakeProvider, make_series, surging_volumes

BENCH = next(i for i in BROAD_INDICES if i.key == BENCHMARK_KEY).symbol


def rising(n=300, drift=0.0025, amp=0.035, period=22):
    return [100 * ((1 + drift) ** i) * (1 + amp * math.sin(2 * math.pi * i / period)) for i in range(n)]


def _series():
    return {
        BENCH: make_series(BENCH, rising(drift=0.0008), "NIFTY 50"),
        "GOOD.NS": make_series("GOOD.NS", rising(), "Good Ltd",
                               volumes=surging_volumes(300, 2_000_000, 2.0)),
        "WEAK.NS": make_series("WEAK.NS", rising(drift=-0.003), "Weak Ltd"),
        "THIN.NS": make_series("THIN.NS", rising(n=40), "Thin Ltd"),
    }


def _client(provider=None):
    app = create_app()
    app.dependency_overrides[get_technical_service] = lambda: TechnicalService(
        provider=provider or FakeProvider(_series())
    )
    return TestClient(app)


@pytest.fixture()
def client():
    with _client() as c:
        yield c


def test_analyze_returns_every_section(client):
    body = client.get("/api/v1/technical/analyze/GOOD").json()
    for key in ("trend", "momentum", "volume", "structure", "levels", "volatility",
                "setups", "score", "indicators", "data_quality"):
        assert body[key] is not None, key


def test_analyze_carries_required_provenance(client):
    body = client.get("/api/v1/technical/analyze/GOOD").json()
    assert body["symbol"].endswith("GOOD.NS")
    assert body["exchange"] == "NSE"
    assert body["timeframe"] == "daily"
    assert body["source"]
    assert body["delayed"] is True
    assert body["as_of"]
    assert body["candles_analysed"] > 0
    assert body["data_quality"]["status"] in ("ok", "degraded")


def test_unknown_symbol_is_503_not_a_fabricated_report(client):
    response = client.get("/api/v1/technical/analyze/NOSUCH")
    assert response.status_code == 503
    assert "returned nothing" in response.json()["detail"]


def test_intraday_timeframe_is_rejected_with_a_reason(client):
    response = client.get("/api/v1/technical/analyze/GOOD?timeframe=5m")
    assert response.status_code == 422


def test_weekly_timeframe_aggregates(client):
    body = client.get("/api/v1/technical/analyze/GOOD?timeframe=weekly").json()
    assert body["timeframe"] == "weekly"
    assert body["candles_analysed"] < 300


def test_focused_routes_return_their_section(client):
    for path, key in (
        ("trend", "classification"), ("momentum", "classification"),
        ("volume", "classification"), ("structure", "classification"),
        ("levels", "method"), ("volatility", "classification"),
        ("setups", "conclusion"), ("score", "total"), ("indicators", "rsi14"),
    ):
        body = client.get(f"/api/v1/technical/{path}/GOOD").json()
        assert key in body, path


def test_score_never_claims_to_be_a_probability(client):
    body = client.get("/api/v1/technical/score/GOOD").json()
    assert "not a probability" in body["disclaimer"].lower()
    assert round(sum(body["weights"].values()), 6) == 100.0


def test_trade_levels_route_reports_refusal_reasons(client):
    body = client.get("/api/v1/technical/trade-levels/WEAK?setup=breakout").json()
    assert body["available"] is False
    assert body["refused_because"]
    assert "Hypothetical" in body["disclaimer"]


def test_unknown_setup_key_is_404(client):
    assert client.get("/api/v1/technical/trade-levels/GOOD?setup=nope").status_code == 404


def test_chart_route_returns_candles_and_overlays(client):
    body = client.get("/api/v1/technical/chart/GOOD").json()
    assert body["candles"]
    assert len(body["ema20"]) == len(body["candles"])
    assert body["rsi14"]
    assert body["macd"] is not None
    assert body["delayed"] is True


def test_compare_ranks_and_summarises(client):
    body = client.post(
        "/api/v1/technical/compare", json={"symbols": ["GOOD", "WEAK"]}
    ).json()
    assert len(body["rows"]) == 2
    assert body["ranked_by_score"][0].endswith("GOOD.NS")
    assert body["summary"]
    assert "not a recommendation" in body["disclaimer"].lower()


def test_compare_rejects_an_empty_or_oversized_list(client):
    assert client.post("/api/v1/technical/compare", json={"symbols": []}).status_code == 422
    assert client.post(
        "/api/v1/technical/compare", json={"symbols": [f"S{i}" for i in range(11)]}
    ).status_code == 422


def test_compare_notes_unanalysable_symbols(client):
    body = client.post(
        "/api/v1/technical/compare", json={"symbols": ["GOOD", "NOSUCH"]}
    ).json()
    assert any("Could not be analysed" in n for n in body["notes"])


def test_thin_history_is_degraded_and_blocks_levels(client):
    body = client.get("/api/v1/technical/analyze/THIN").json()
    assert body["data_quality"]["status"] == "degraded"
    assert body["setups"]["conclusion"] == "NO VALID SETUP"
    for levels in body["trade_levels"].values():
        assert levels["available"] is False


def test_capabilities_documents_limits(client):
    body = client.get("/api/v1/technical/capabilities").json()
    assert "intraday" in body
    assert body["agent_tools"]
    assert body["not_included_in_this_phase"]


def test_total_provider_failure_is_not_disguised():
    with _client(provider=EmptyProvider()) as c:
        assert c.get("/api/v1/technical/analyze/GOOD").status_code == 503


def test_earlier_phases_still_work(client):
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/meta").status_code == 200
    assert client.get("/api/v1/market/sources").status_code == 200
    assert client.get("/api/v1/scanner/profiles").status_code == 200
