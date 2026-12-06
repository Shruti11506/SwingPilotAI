"""Metadata endpoint and roadmap integrity."""

from app.core.phases import PHASES


def test_meta_exposes_configuration(client):
    body = client.get("/api/v1/meta").json()
    assert body["name"] == "SwingPilot AI"
    assert body["tagline"] == "Scan smarter. Validate setups. Control risk."
    assert body["default_holding_period_days"] > 0
    assert 0 < body["default_risk_per_trade_pct"] <= 10


def test_all_ten_phases_are_described(client):
    phases = client.get("/api/v1/meta").json()["phases"]
    assert [p["number"] for p in phases] == list(range(1, 11))
    assert all(p["capabilities"] for p in phases)


def test_only_delivered_phases_claim_to_be_implemented():
    """Phases 1-4 are built. Update this list only when a phase actually ships."""
    implemented = [p["number"] for p in PHASES if p["status"] == "implemented"]
    assert implemented == [1, 2, 3, 4, 5, 6, 7, 8, 10], "Only delivered phases may be marked implemented"


def test_phase_keys_are_unique():
    keys = [p["key"] for p in PHASES]
    assert len(keys) == len(set(keys))
