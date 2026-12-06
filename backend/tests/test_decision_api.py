"""Phase 6 API: routing, validation and the failure contract.

Driven by fake providers through FastAPI's dependency overrides. No network and
no database. The decision service is injected wholesale, with Phase 2-5
services replaced by offline stand-ins, so the routes are exercised without
reaching Yahoo.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.decision import get_decision_service
from app.data.base import DataUnavailable, RateLimited
from app.data.cache import market_cache
from app.decision.inputs import DecisionInputs, UserPreferences
from app.main import create_app
from app.services.decision_service import DecisionService
from tests.fixtures import decisions as D


class OfflineDecisionService(DecisionService):
    """The real pipeline over fixture inputs: every engine runs, nothing fetches."""

    def __init__(self, scenario="scenario_clean", raises=None):
        self._scenario = scenario
        self._raises = raises

    def yahoo_symbol(self, symbol: str) -> str:
        symbol = symbol.strip().upper()
        return symbol if "." in symbol or symbol.startswith("^") else f"{symbol}.NS"

    def gather(self, symbol, preferences=None, refresh=False, today=None) -> DecisionInputs:
        if self._raises is not None:
            raise self._raises
        inputs = getattr(D, self._scenario)()
        inputs.symbol = self.yahoo_symbol(symbol)
        inputs.preferences = (preferences or UserPreferences()).normalised()
        return inputs

    def _evaluate(self, symbol, preferences=None, refresh=False, today=None):
        return super()._evaluate(symbol, preferences=preferences, refresh=refresh, today=D.TODAY)

    def check_safety(self, symbol, **kw):
        from app.decision.safety import evaluate_safety

        return evaluate_safety(self.gather(symbol, **kw), today=D.TODAY)

    def challenge_trade_setup(self, symbol, **kw):
        from app.decision.classify import classify_setups
        from app.decision.critic import challenge_trade
        from app.decision.levels import generate_levels
        from app.decision.safety import evaluate_safety

        inputs = self.gather(symbol, **kw)
        classification = classify_setups(inputs)
        plan = generate_levels(inputs, classification.primary)
        return challenge_trade(
            inputs, classification.primary, plan, evaluate_safety(inputs, today=D.TODAY)
        )

    def evaluate_opportunity(self, symbol, **kw):
        from app.decision.classify import classify_setups
        from app.decision.opportunity import evaluate_opportunity
        from app.decision.safety import evaluate_safety
        from app.decision.signals import fuse_signals

        inputs = self.gather(symbol, **kw)
        return evaluate_opportunity(
            inputs, fuse_signals(inputs), classify_setups(inputs),
            evaluate_safety(inputs, today=D.TODAY),
        )


def build_client(scenario="scenario_clean", raises=None) -> TestClient:
    market_cache.clear()
    service = OfflineDecisionService(scenario=scenario, raises=raises)
    app = create_app()
    app.dependency_overrides[get_decision_service] = lambda: service
    return TestClient(app)


@pytest.fixture
def client():
    with build_client() as c:
        yield c


# --------------------------------------------------------------------------- #
# Every route answers
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/decision/capabilities",
        "/api/v1/decision/signals/TESTCO",
        "/api/v1/decision/setup/TESTCO",
        "/api/v1/decision/opportunity/TESTCO",
        "/api/v1/decision/levels/TESTCO",
        "/api/v1/decision/safety/TESTCO",
        "/api/v1/decision/critic/TESTCO",
        "/api/v1/decision/decide/TESTCO",
        "/api/v1/decision/scenarios/TESTCO?capital=5000",
    ],
)
def test_every_get_route_answers(client, path):
    response = client.get(path)
    assert response.status_code == 200, f"{path} -> {response.status_code} {response.text[:200]}"


def test_the_plan_route_answers_and_returns_every_section(client):
    response = client.post("/api/v1/decision/plan/TESTCO", json={"capital": 5000})
    assert response.status_code == 200, response.text[:300]
    body = response.json()
    for section in (
        "decision", "decision_definition", "setup_name", "entry_trigger", "stop_loss",
        "target1", "risk_reward", "bullish_evidence", "bearish_evidence", "counter_thesis",
        "critic_verdict", "budget", "why_worth_considering", "why_it_might_fail",
        "what_must_happen_next", "notice",
    ):
        assert section in body, f"the plan is missing {section}"
    assert body["notice"]


def test_the_compare_route_ranks_and_may_recommend_nobody(client):
    response = client.post(
        "/api/v1/decision/compare",
        json={"symbols": ["TESTCO", "OTHERCO"], "preferences": {"capital": 5000}},
    )
    assert response.status_code == 200, response.text[:300]
    body = response.json()
    assert len(body["candidates"]) == 2
    assert body["disclaimer"]
    assert "no_trade" in body


def test_capabilities_publishes_the_rules(client):
    body = client.get("/api/v1/decision/capabilities").json()
    assert set(body["decisions"]) == {
        "STRONG_CANDIDATE", "CANDIDATE", "WATCHLIST",
        "WAIT_FOR_CONFIRMATION", "NO_TRADE", "REJECTED",
    }
    assert len(body["setup_statuses"]) == 8
    assert round(sum(body["signal_weights"].values()), 1) == 100.0
    assert round(sum(body["opportunity_weights"].values()), 1) == 100.0
    assert body["fusion_methodology"]
    assert body["charges_note"]
    assert any("Phase 7" in item for item in body["not_implemented"])
    assert any("authorisation" in item for item in body["not_implemented"])


def test_the_signals_route_marks_unreadable_signals_as_unavailable(client):
    body = client.get("/api/v1/decision/signals/TESTCO").json()
    assert body["signals"]
    for signal in body["signals"]:
        if not signal["available"]:
            assert signal["unavailable_reason"]


def test_the_setup_route_publishes_the_lifecycle(client):
    body = client.get("/api/v1/decision/setup/TESTCO").json()
    assert len(body["statuses_supported"]) == 8
    assert body["conclusion"]


def test_the_decide_route_publishes_every_classification_definition(client):
    body = client.get("/api/v1/decision/decide/TESTCO").json()
    assert body["decision"] in body["classifications"]
    assert body["definition"] == body["classifications"][body["decision"]]
    assert "not a prediction" in body["notice"]


def test_the_levels_route_returns_refusals_rather_than_invented_levels():
    with build_client(scenario="scenario_a") as client:
        body = client.get("/api/v1/decision/levels/TESTCO").json()
        assert body["available"] is False
        assert body["refused_because"]
        assert body["risk_reward"] is not None
        assert body["risk_reward"]["valid"] is False


def test_the_scenarios_route_without_capital_explains_itself(client):
    body = client.get("/api/v1/decision/scenarios/TESTCO").json()
    assert body["feasible"] is False
    assert body["reasons_infeasible"]


# --------------------------------------------------------------------------- #
# The arithmetic route needs no provider at all
# --------------------------------------------------------------------------- #
def test_the_risk_reward_route_prices_a_callers_own_levels(client):
    response = client.post(
        "/api/v1/decision/risk-reward",
        json={"entry_low": 250, "entry_high": 250, "stop_loss": 240,
              "target1": 270, "target2": 280},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is True
    assert body["risk_reward"] == 2.0
    assert body["risk_per_share"] == 10.0
    assert body["meets_threshold"] is True


def test_the_risk_reward_route_reports_an_illogical_stop(client):
    body = client.post(
        "/api/v1/decision/risk-reward",
        json={"entry_low": 250, "stop_loss": 260, "target1": 270},
    ).json()
    assert body["valid"] is False
    assert any("must sit below the entry" in error for error in body["errors"])


def test_the_risk_reward_route_rejects_a_non_positive_price(client):
    response = client.post(
        "/api/v1/decision/risk-reward",
        json={"entry_low": 250, "stop_loss": 0, "target1": 270},
    )
    assert response.status_code == 422


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def test_a_negative_capital_is_rejected(client):
    assert client.get("/api/v1/decision/scenarios/TESTCO?capital=-100").status_code == 422


def test_an_unknown_risk_preference_is_rejected(client):
    assert client.get("/api/v1/decision/levels/TESTCO?risk_preference=reckless").status_code == 422


def test_a_comparison_needs_at_least_one_symbol_and_caps_at_eight(client):
    assert client.post("/api/v1/decision/compare", json={"symbols": []}).status_code == 422
    assert client.post(
        "/api/v1/decision/compare", json={"symbols": [f"S{i}" for i in range(9)]}
    ).status_code == 422


def test_an_invalid_horizon_is_rejected(client):
    response = client.post(
        "/api/v1/decision/plan/TESTCO", json={"horizon": "10y"}
    )
    assert response.status_code == 422


def test_a_setup_key_that_was_not_found_is_reported_not_invented(client):
    body = client.get("/api/v1/decision/levels/TESTCO?setup_key=not_a_setup").json()
    assert body["available"] is False
    assert any("not_a_setup" in reason for reason in body["refused_because"])


# --------------------------------------------------------------------------- #
# The failure contract
# --------------------------------------------------------------------------- #
def test_a_provider_outage_is_a_503_with_the_reason():
    with build_client(raises=DataUnavailable("Yahoo returned no rows for TESTCO.NS")) as client:
        response = client.get("/api/v1/decision/decide/TESTCO")
        assert response.status_code == 503
        assert "TESTCO" in response.json()["detail"]


def test_a_rate_limit_is_a_429_and_returns_no_decision():
    with build_client(raises=RateLimited("too many requests")) as client:
        response = client.get("/api/v1/decision/decide/TESTCO")
        assert response.status_code == 429
        detail = response.json()["detail"].lower()
        assert "rate limiting" in detail
        assert "no decision is returned" in detail


# --------------------------------------------------------------------------- #
# Phase 1-5 integration
# --------------------------------------------------------------------------- #
def test_the_earlier_phases_still_answer_alongside_phase_six(client):
    for path in (
        "/api/v1/health", "/api/v1/meta", "/api/v1/technical/capabilities",
        "/api/v1/fundamentals/providers", "/api/v1/news/sectors",
        "/api/v1/research/ai-status",
    ):
        assert client.get(path).status_code == 200, path


def test_meta_reports_phase_six_as_implemented(client):
    phases = client.get("/api/v1/meta").json()["phases"]
    implemented = [p["number"] for p in phases if p["status"] == "implemented"]
    # Phase 7 ships alongside Phase 6; both (and all earlier) are implemented.
    assert implemented == [1, 2, 3, 4, 5, 6, 7, 8]
