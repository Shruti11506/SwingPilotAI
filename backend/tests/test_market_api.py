"""Market API behaviour, driven entirely by deterministic fixtures.

The provider is replaced, so these tests never touch the network and never
depend on what the market did today.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.market import get_market_service
from app.core.market_config import BENCHMARK_KEY, BROAD_INDICES, SECTORS, VIX_SYMBOL
from app.data.universe import Universe
from app.main import create_app
from app.services.market_service import MarketService
from tests.fixtures.market import EmptyProvider, FakeProvider, make_series, trending, wavy
from datetime import date


def _full_series():
    series = {}
    for spec in BROAD_INDICES:
        series[spec.symbol] = make_series(spec.symbol, wavy(n=300, amplitude=6.0), spec.name)
    for spec in SECTORS:
        series[spec.symbol] = make_series(spec.symbol, trending(n=300, drift=0.002), spec.name)
    series[VIX_SYMBOL] = make_series(VIX_SYMBOL, trending(n=300, drift=0.0005), "India VIX")
    # Breadth universe members.
    for i in range(10):
        series[f"UP{i}.NS"] = make_series(f"UP{i}.NS", trending(n=300, drift=0.003))
    return series


def _universe():
    return Universe(
        symbols=[f"UP{i}" for i in range(10)],
        name="TEST UNIVERSE",
        source="fixture",
        as_of=date(2026, 11, 1),
        is_fallback=True,
    )


def _client(provider):
    app = create_app()
    app.dependency_overrides[get_market_service] = lambda: MarketService(
        provider=provider, universe=_universe()
    )
    return TestClient(app)


@pytest.fixture()
def client():
    with _client(FakeProvider(_full_series())) as c:
        yield c


@pytest.fixture()
def starved_client():
    with _client(EmptyProvider()) as c:
        yield c


# --- happy path -------------------------------------------------------------
def test_overview_returns_every_section(client):
    body = client.get("/api/v1/market/overview").json()
    for key in ("source", "regime", "indices", "breadth", "sectors", "volatility", "levels", "briefing"):
        assert key in body


def test_source_is_labelled_delayed_and_carries_a_session_date(client):
    source = client.get("/api/v1/market/overview").json()["source"]
    assert source["delayed"] is True
    assert source["as_of"] is not None
    assert source["as_of_note"]
    assert "live" not in source["as_of_note"].lower()


def test_indices_carry_real_changes_and_history(client):
    indices = client.get("/api/v1/market/indices").json()
    assert len(indices) == len(BROAD_INDICES)
    benchmark = next(i for i in indices if i["key"] == BENCHMARK_KEY)
    assert benchmark["available"] is True
    assert benchmark["last_close"] is not None
    assert benchmark["change_pct"] is not None
    assert len(benchmark["history"]) > 50
    assert benchmark["trend"]["label"]


def test_regime_exposes_weights_components_and_limitations(client):
    regime = client.get("/api/v1/market/regime").json()
    assert regime["classification"]
    assert 0.0 <= regime["confidence"] <= 1.0
    assert regime["components"]
    assert regime["limitations"]
    assert round(sum(regime["weights"].values()), 6) == 1.0


def test_posture_is_one_of_the_four_documented_values(client):
    regime = client.get("/api/v1/market/regime").json()
    assert regime["posture"] in ("aggressive", "selective", "defensive", "no_edge")


def test_briefing_is_built_from_sections_and_disclaims_news(client):
    briefing = client.get("/api/v1/market/briefing").json()
    titles = [s["title"] for s in briefing["sections"]]
    assert "Market overview" in titles
    assert "Swing trader outlook" in titles
    assert "news" in briefing["disclaimer"].lower()


def test_breadth_reports_universe_coverage(client):
    breadth = client.get("/api/v1/market/overview").json()["breadth"]
    assert breadth["universe_size"] == 10
    assert breadth["symbols_with_data"] == 10
    assert breadth["participation"] != "unavailable"


def test_breadth_can_be_skipped(client):
    body = client.get("/api/v1/market/overview?breadth=false").json()
    assert body["breadth"]["participation"] == "unavailable"


def test_sources_endpoint_documents_limits():
    with _client(FakeProvider({})) as c:
        body = c.get("/api/v1/market/sources").json()
    assert body["cost"] == "free"
    assert body["requires_authentication"] is False
    assert "delayed" in body["timeliness"]
    assert body["not_available_in_this_phase"]


# --- degraded path ----------------------------------------------------------
def test_no_data_degrades_honestly_rather_than_fabricating(starved_client):
    body = starved_client.get("/api/v1/market/overview").json()
    assert body["source"]["state"] == "unavailable"
    assert body["regime"]["classification"] == "unavailable"
    assert body["regime"]["score"] is None
    assert all(i["available"] is False for i in body["indices"])
    assert body["breadth"]["participation"] == "unavailable"
    assert body["volatility"]["classification"] == "unavailable"


def test_unavailable_indices_explain_why(starved_client):
    indices = starved_client.get("/api/v1/market/indices").json()
    assert all(i["unavailable_reason"] for i in indices)
    assert all(i["last_close"] is None for i in indices)


def test_briefing_still_renders_when_everything_is_missing(starved_client):
    briefing = starved_client.get("/api/v1/market/briefing").json()
    assert briefing["headline"]
    assert briefing["sections"]


def test_cache_clear_is_reported():
    with _client(FakeProvider(_full_series())) as c:
        body = c.post("/api/v1/market/cache/clear").json()
    assert "cleared" in body and "now" in body


def test_phase_one_endpoints_are_untouched(client):
    """Phase 2 must not break Phase 1."""
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/meta").status_code == 200
    assert client.get("/").status_code == 200
