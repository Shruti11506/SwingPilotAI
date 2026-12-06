"""Eligibility, liquidity and volatility filters."""

from datetime import date

import pytest

from app.scanner.eligibility import EligibilityConfig, check_eligibility
from app.scanner.metrics import compute_metrics
from tests.fixtures.market import make_series, trending

TODAY = date(2024, 10, 27)   # fixtures start 2024-01-01


def _metrics(closes, volumes=None, symbol="TEST.NS"):
    return compute_metrics(make_series(symbol, closes, volumes=volumes), None)


def test_healthy_stock_passes():
    result = check_eligibility(_metrics(trending(n=300, drift=0.002)), EligibilityConfig(), TODAY)
    assert result.eligible is True
    assert result.rejections == []


def test_penny_stock_is_rejected_with_a_reason():
    result = check_eligibility(
        _metrics([4.0 + i * 0.001 for i in range(300)]), EligibilityConfig(), TODAY
    )
    assert result.eligible is False
    assert "price_below_minimum" in [r.code for r in result.rejections]
    assert result.primary_reason


def test_short_history_is_rejected():
    result = check_eligibility(_metrics(trending(n=20)), EligibilityConfig(), date(2024, 1, 25))
    assert result.eligible is False
    assert result.rejections[0].code == "insufficient_history"


def test_stale_data_is_rejected():
    result = check_eligibility(_metrics(trending(n=300)), EligibilityConfig(), date(2026, 11, 29))
    assert result.eligible is False
    assert "stale_data" in [r.code for r in result.rejections]


def test_illiquid_stock_is_rejected():
    config = EligibilityConfig(min_avg_volume=10_000_000)
    result = check_eligibility(_metrics(trending(n=300, drift=0.002)), config, TODAY)
    assert result.eligible is False
    assert "insufficient_liquidity" in [r.code for r in result.rejections]


def test_excessive_volatility_is_rejected():
    config = EligibilityConfig(max_atr_pct=0.5)
    result = check_eligibility(_metrics(trending(n=300, drift=0.002)), config, TODAY)
    assert result.eligible is False
    assert "excessive_volatility" in [r.code for r in result.rejections]


def test_too_quiet_is_rejected_when_a_minimum_is_set():
    config = EligibilityConfig(min_atr_pct=50.0)
    result = check_eligibility(_metrics(trending(n=300, drift=0.002)), config, TODAY)
    assert "insufficient_volatility" in [r.code for r in result.rejections]


def test_maximum_price_is_applied_only_when_configured():
    metrics = _metrics(trending(n=300, drift=0.002))
    assert check_eligibility(metrics, EligibilityConfig(), TODAY).eligible is True
    capped = check_eligibility(metrics, EligibilityConfig(max_price=50.0), TODAY)
    assert "price_above_maximum" in [r.code for r in capped.rejections]


def test_no_data_is_rejected_immediately():
    result = check_eligibility(_metrics([]), EligibilityConfig(), TODAY)
    assert result.eligible is False
    assert result.rejections[0].code == "no_data"


def test_missing_volume_rejects_rather_than_assuming_liquidity():
    series = make_series("NOVOL.NS", trending(n=300, drift=0.002))
    for bar in series.bars:
        object.__setattr__(bar, "volume", None)
    result = check_eligibility(compute_metrics(series, None), EligibilityConfig(), TODAY)
    assert "liquidity_unknown" in [r.code for r in result.rejections]


def test_config_describes_itself():
    assert len(EligibilityConfig().describe()) >= 5
