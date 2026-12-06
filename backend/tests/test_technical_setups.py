"""Setup detection, trade levels and the technical score."""

import math

from app.technical.report import build_report
from app.technical.scoring import WEIGHTS, score_technicals
from app.technical.setups import AnalysisBundle, detect_setups
from app.technical.trade_levels import MIN_RISK_REWARD, calculate_levels
from tests.fixtures.market import make_series, surging_volumes, trending, wavy
from datetime import date

TODAY = date(2024, 10, 27)
BENCH = {"1d": 0.1, "1w": 0.4, "1m": 1.2, "3m": 3.0}


def rising(n=300, drift=0.0025, amp=0.035, period=22):
    return [100 * ((1 + drift) ** i) * (1 + amp * math.sin(2 * math.pi * i / period)) for i in range(n)]


def _report(closes, volumes=None, symbol="X.NS"):
    return build_report(make_series(symbol, closes, volumes=volumes), BENCH, today=TODAY)


def _bundle(report) -> AnalysisBundle:
    return AnalysisBundle(
        price=report.price, trend=report.trend, momentum=report.momentum,
        volume=report.volume, structure=report.structure, levels=report.levels,
        volatility=report.volatility, relative_strength_1m=report.relative_strength_1m,
        data_degraded=report.data_quality.status != "ok",
    )


# --- detection ---------------------------------------------------------------
def test_four_setups_are_always_evaluated():
    scan = detect_setups(_bundle(_report(rising())))
    assert {s.key for s in scan.setups} == {"breakout", "pullback", "continuation", "consolidation"}


def test_downtrend_yields_no_valid_setup():
    scan = detect_setups(_bundle(_report(rising(drift=-0.003))))
    assert scan.conclusion == "NO VALID SETUP"
    assert scan.reasons_no_setup


def test_every_setup_carries_evidence_or_concerns():
    scan = detect_setups(_bundle(_report(rising())))
    for setup in scan.setups:
        assert setup.evidence or setup.concerns


def test_pullback_requires_an_uptrend():
    scan = detect_setups(_bundle(_report(rising(drift=-0.002))))
    pullback = next(s for s in scan.setups if s.key == "pullback")
    assert pullback.valid is False
    assert any("uptrend" in c for c in pullback.concerns)


def test_degraded_data_blocks_every_setup():
    report = _report(trending(n=45, drift=0.003))
    scan = detect_setups(_bundle(report))
    assert scan.conclusion == "NO VALID SETUP"
    assert any("degraded" in r for r in scan.reasons_no_setup)


def test_consolidation_warns_that_direction_is_unknown():
    report = _report(wavy(n=300, amplitude=3.0, period=30))
    scan = detect_setups(_bundle(report))
    consolidation = next(s for s in scan.setups if s.key == "consolidation")
    if consolidation.valid:
        assert any("not knowable in advance" in c for c in consolidation.concerns)


# --- trade levels -------------------------------------------------------------
def test_no_levels_for_an_invalid_setup():
    report = _report(rising(drift=-0.003))
    scan = detect_setups(_bundle(report))
    for setup in scan.setups:
        levels = calculate_levels(_bundle(report), setup)
        assert levels.available is False
        assert levels.refused_because


def test_levels_are_internally_consistent_when_produced():
    report = _report(rising())
    bundle = _bundle(report)
    produced = [
        calculate_levels(bundle, s)
        for s in detect_setups(bundle).setups
    ]
    for levels in [p for p in produced if p.available]:
        entry = (levels.entry_zone_low + levels.entry_zone_high) / 2
        assert levels.stop_loss < entry < levels.target1
        assert levels.risk_per_share > 0
        assert levels.reward_per_share > 0
        assert levels.risk_reward >= MIN_RISK_REWARD
        assert levels.stop_basis and levels.target1_basis
        assert "Hypothetical" in levels.disclaimer


def test_consolidation_never_produces_levels():
    report = _report(wavy(n=300, amplitude=3.0, period=30))
    bundle = _bundle(report)
    consolidation = next(s for s in detect_setups(bundle).setups if s.key == "consolidation")
    levels = calculate_levels(bundle, consolidation)
    assert levels.available is False


def test_poor_risk_reward_is_refused():
    """Every produced plan clears the minimum; anything below it is refused."""
    report = _report(rising())
    bundle = _bundle(report)
    for setup in detect_setups(bundle).setups:
        levels = calculate_levels(bundle, setup)
        if not levels.available and levels.risk_reward is not None:
            assert levels.risk_reward < MIN_RISK_REWARD
            assert any("Risk/reward" in r for r in levels.refused_because)


# --- scoring --------------------------------------------------------------------
def test_score_weights_total_one_hundred():
    assert sum(WEIGHTS.values()) == 100.0


def test_score_is_bounded_and_explained():
    report = _report(rising())
    score = score_technicals(_bundle(report))
    assert 0 <= score.total <= 100
    assert score.components
    assert score.interpretation
    assert "not a probability" in score.disclaimer.lower()


def test_stronger_chart_scores_higher():
    strong = score_technicals(_bundle(_report(rising(drift=0.004))))
    weak = score_technicals(_bundle(_report(rising(drift=-0.004))))
    assert strong.total > weak.total


def test_missing_components_lower_coverage():
    bars = make_series("N.NS", rising())
    for bar in bars.bars:
        object.__setattr__(bar, "volume", None)
    report = build_report(bars, None, today=TODAY)
    score = score_technicals(_bundle(report))
    assert score.coverage < 1.0
    assert any("no data for" in n for n in score.negatives)


def test_data_quality_factor_reduces_the_score():
    report = _report(rising())
    full = score_technicals(_bundle(report), 1.0)
    reduced = score_technicals(_bundle(report), 0.8)
    assert reduced.total < full.total
    assert any("data-quality" in n for n in reduced.negatives)


def test_component_points_match_value_times_weight():
    score = score_technicals(_bundle(_report(rising())))
    for component in score.components:
        if component.value is not None:
            assert abs(component.points - component.value * component.weight) < 0.02


def test_scoring_is_deterministic():
    report = _report(rising())
    assert score_technicals(_bundle(report)).total == score_technicals(_bundle(report)).total


# --- full report ------------------------------------------------------------------
def test_report_carries_full_provenance():
    report = _report(rising())
    assert report.symbol and report.exchange == "NSE"
    assert report.timeframe == "daily"
    assert report.source and report.delayed is True
    assert report.as_of is not None
    assert report.candles_analysed > 0
    assert report.data_quality is not None


def test_report_on_unusable_data_explains_itself():
    report = build_report(make_series("E.NS", []), BENCH, today=TODAY)
    assert report.status == "unusable"
    assert report.trend is None
    assert report.cannot_calculate


def test_report_is_degraded_on_thin_history():
    report = _report(trending(n=45, drift=0.002))
    assert report.status == "degraded"
    assert report.score.data_quality_factor < 1.0
