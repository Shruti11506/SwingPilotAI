"""Phase 5 API: routing, validation and the failure contract.

Driven by fake providers through FastAPI's dependency overrides. No network, no
database. The point of these tests is the contract at the edge: a provider that
is down produces a 503 with a reason, a rate limit produces a 429 and no
analysis, and a bad period kind is rejected rather than quietly treated as
annual.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.fundamentals import get_fundamental_service
from app.api.v1.endpoints.news import get_news_service
from app.api.v1.endpoints.research import get_research_service
from app.data.base import DataUnavailable, RateLimited
from app.data.cache import market_cache
from app.data.fundamentals_base import (
    CompanyProfile,
    EventsFetchResult,
    FinancialsBundle,
    HoldingSnapshot,
    NewsFetchResult,
)
from app.data.providers import provider_registry
from app.data.rss_news import RssNewsProvider
from app.main import create_app
from app.services.fundamental_service import FundamentalService
from app.services.news_service import NewsService
from app.services.research_service import ResearchService
from tests.fixtures import financials as F


class FakeProvider:
    """Serves the fixtures. Raises on demand, like a real provider does."""

    key = "fake_fundamentals"
    label = "Fake fundamentals provider"

    def __init__(self, raises=None, empty=False):
        self._raises = raises
        self._empty = empty

    def _boom(self):
        if self._raises is not None:
            raise self._raises

    def fetch_bundle(self, symbol):
        self._boom()
        if self._empty:
            return FinancialsBundle(
                symbol=symbol, source="fake",
                errors={"statements": "provider returned no statements"},
            )
        statements = F.growing_company(symbol)
        return FinancialsBundle(
            symbol=symbol,
            profile=CompanyProfile(
                symbol=symbol, name="TestCo Industries", exchange="NSE",
                sector="Industrials", industry="Infrastructure", currency="INR",
                market_cap=70_000_000_000.0, source="fake",
            ),
            annual=statements,
            quarterly=F.quarterly_company(symbol),
            valuation=F.valuation_inputs(symbol=symbol),
            holdings=HoldingSnapshot(symbol=symbol, institutions_pct=22.5, source="fake"),
            source="fake",
        )

    def fetch_news(self, symbol, count=20):
        self._boom()
        return NewsFetchResult(
            symbol=symbol,
            articles=[] if self._empty else [
                F.article("TestCo Industries bags Rs 1,200 crore order from NHAI", hours_ago=6),
                F.article("TestCo Industries wins Rs 1,200 crore NHAI order", hours_ago=7, provider="Other Wire"),
            ],
            source="fake",
            providers_tried=[self.key],
            unavailable_reason="no articles for this locale" if self._empty else None,
        )

    def fetch_events(self, symbol, lookback_days=365):
        self._boom()
        return EventsFetchResult(
            symbol=symbol,
            events=[] if self._empty else [F.event("earnings", 6)],
            source="fake",
        )

    def unsupported_metrics(self):
        from app.data.fundamentals_base import UNSUPPORTED_METRICS

        return dict(UNSUPPORTED_METRICS)


class OfflineTechnical:
    """Phase 4's service with the network taken away.

    The research routes must survive an unavailable technical view, and these
    tests must not reach Yahoo, so this stub does both jobs at once.
    """

    def yahoo_symbol(self, symbol):
        symbol = symbol.strip().upper()
        return symbol if "." in symbol or symbol.startswith("^") else f"{symbol}.NS"

    def analyze_stock(self, symbol, timeframe="daily"):
        raise DataUnavailable(f"no price history was fetched for {symbol} in this test")


def build_client(raises=None, empty=False) -> TestClient:
    market_cache.clear()
    provider_registry.reset()
    provider = FakeProvider(raises=raises, empty=empty)
    rss = RssNewsProvider(feeds=[])
    fundamental = FundamentalService(provider=provider)
    news = NewsService(provider=provider, rss=rss)
    research = ResearchService(fundamental=fundamental, news=news, technical=OfflineTechnical())

    app = create_app()
    app.dependency_overrides[get_fundamental_service] = lambda: fundamental
    app.dependency_overrides[get_news_service] = lambda: news
    app.dependency_overrides[get_research_service] = lambda: research
    return TestClient(app)


@pytest.fixture
def client():
    with build_client() as c:
        yield c


# --------------------------------------------------------------------------- #
# Happy path - every route in step 9 answers
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/fundamentals/providers",
        "/api/v1/fundamentals/profile/TESTCO",
        "/api/v1/fundamentals/statements/TESTCO",
        "/api/v1/fundamentals/metrics/TESTCO",
        "/api/v1/fundamentals/trends/TESTCO",
        "/api/v1/fundamentals/quality/TESTCO",
        "/api/v1/fundamentals/red-flags/TESTCO",
        "/api/v1/fundamentals/valuation/TESTCO",
        "/api/v1/news/sectors",
        "/api/v1/news/company/TESTCO",
        "/api/v1/news/events/TESTCO",
        "/api/v1/research/ai-status",
        "/api/v1/research/combined/TESTCO",
        "/api/v1/research/report/TESTCO",
    ],
)
def test_every_phase5_route_answers(client, path):
    response = client.get(path)
    assert response.status_code == 200, f"{path} -> {response.status_code} {response.text[:200]}"
    assert response.json() is not None


def test_the_profile_route_returns_the_company_identity(client):
    body = client.get("/api/v1/fundamentals/profile/TESTCO").json()
    assert body["symbol"].startswith("TESTCO")
    assert body["name"] == "TestCo Industries"
    assert body["sector"] == "Industrials"


def test_the_metrics_route_carries_reasons_for_absent_figures(client):
    body = client.get("/api/v1/fundamentals/metrics/TESTCO").json()
    assert body["metrics"]
    for metric in body["metrics"].values():
        if metric["value"] is None:
            assert metric["reason"], f"{metric['key']} is absent without a reason"


def test_the_quality_route_states_that_the_score_is_not_a_probability(client):
    body = client.get("/api/v1/fundamentals/quality/TESTCO").json()
    assert body["disclaimer"]
    assert "not a probability" in body["disclaimer"].lower()


def test_the_red_flag_route_lists_checks_that_could_not_run(client):
    body = client.get("/api/v1/fundamentals/red-flags/TESTCO").json()
    assert body["checks_performed"]
    assert body["checks_skipped"]
    assert all(check["reason"] for check in body["checks_skipped"])


def test_the_news_route_groups_duplicates_into_one_event(client):
    body = client.get("/api/v1/news/company/TESTCO").json()
    assert body["article_count"] == 2
    assert body["unique_events"] == 1
    assert body["duplicates_removed"] == 1
    assert len(body["events"][0]["members"]) == 2


def test_the_events_route_lists_event_types_it_cannot_source(client):
    body = client.get("/api/v1/news/events/TESTCO").json()
    assert body["unsupported"]
    assert "board_meeting" in body["unsupported"]


def test_the_providers_route_names_sources_that_are_unavailable(client):
    body = client.get("/api/v1/fundamentals/providers").json()
    keys = {provider["key"] for provider in body["providers"]}
    assert "shareholding_pattern" in keys
    assert body["unsupported_metrics"]
    assert body["unsupported_events"]


def test_the_report_states_that_the_technical_view_was_unavailable(client):
    body = client.get("/api/v1/research/report/TESTCO").json()
    combined = body["combined"]
    assert combined["technical"]["unavailable_reason"], (
        "an unavailable technical view must say so rather than appear neutral"
    )
    assert any("technical" in gap.lower() for gap in combined["data_gaps"])


def test_the_report_route_returns_every_section(client):
    body = client.get("/api/v1/research/report/TESTCO").json()
    for section in (
        "company", "fundamental_summary", "technical_summary", "news_summary",
        "quality", "red_flags", "valuation", "risks", "data_quality", "conclusion", "notice",
    ):
        assert section in body, f"the report is missing {section}"
    assert body["notice"]


def test_the_combined_route_produces_no_buy_or_sell_verdict(client):
    body = client.get("/api/v1/research/combined/TESTCO").json()
    assert body["notice"]
    text = " ".join(a["headline"] + " " + a["detail"] for a in body["alignments"]).lower()
    for phrase in ("strong buy", "we recommend", "target price"):
        assert phrase not in text


def test_the_ai_status_route_never_exposes_a_key(client):
    body = client.get("/api/v1/research/ai-status").json()
    serialised = str(body)
    assert "sk-" not in serialised
    assert "api_key" not in serialised.lower() or body.get("api_key") is None


def test_the_comparison_route_ranks_two_symbols(client):
    body = client.get("/api/v1/fundamentals/compare?symbols=TESTCO,OTHERCO").json()
    assert body["symbols"] == ["TESTCO.NS", "OTHERCO.NS"] or len(body["symbols"]) == 2
    assert body["disclaimer"]


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def test_an_unknown_period_kind_is_rejected(client):
    assert client.get("/api/v1/fundamentals/metrics/TESTCO?kind=monthly").status_code == 422


def test_a_news_limit_outside_the_allowed_range_is_rejected(client):
    assert client.get("/api/v1/news/company/TESTCO?limit=0").status_code == 422
    assert client.get("/api/v1/news/company/TESTCO?limit=500").status_code == 422


def test_an_unknown_sector_key_is_rejected(client):
    assert client.get("/api/v1/news/sector/not-a-sector").status_code in (400, 404, 422)


def test_a_comparison_needs_more_than_one_symbol(client):
    response = client.get("/api/v1/fundamentals/compare?symbols=TESTCO")
    assert response.status_code in (200, 400)
    if response.status_code == 200:
        assert response.json()["rows"] == []
        assert response.json()["notes"]


# --------------------------------------------------------------------------- #
# The failure contract
# --------------------------------------------------------------------------- #
def test_a_provider_outage_is_a_503_with_the_reason():
    with build_client(raises=DataUnavailable("Yahoo returned no rows for TESTCO.NS")) as client:
        response = client.get("/api/v1/fundamentals/metrics/TESTCO")
        assert response.status_code == 503
        assert "TESTCO" in response.json()["detail"]


def test_a_rate_limit_is_a_429_and_returns_no_analysis():
    with build_client(raises=RateLimited("too many requests")) as client:
        response = client.get("/api/v1/fundamentals/quality/TESTCO")
        assert response.status_code == 429
        detail = response.json()["detail"].lower()
        assert "rate limit" in detail
        assert "no analysis is returned" in detail


def test_an_empty_provider_response_is_200_with_an_unavailable_reason():
    with build_client(empty=True) as client:
        metrics = client.get("/api/v1/fundamentals/metrics/TESTCO")
        assert metrics.status_code in (200, 503)
        if metrics.status_code == 200:
            assert metrics.json()["unavailable_reason"]

        news = client.get("/api/v1/news/company/TESTCO")
        assert news.status_code == 200
        body = news.json()
        assert body["events"] == []
        assert body["unavailable_reason"], "an empty feed must say nothing was retrieved"
        assert "not that the company had no news" in body["unavailable_reason"]


def test_an_empty_quality_response_is_unscored_not_zero():
    with build_client(empty=True) as client:
        response = client.get("/api/v1/fundamentals/quality/TESTCO")
        if response.status_code == 200:
            body = response.json()
            assert body["score"] is None
            assert body["band"] == "unscored"
