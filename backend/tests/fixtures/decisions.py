"""Deterministic Phase 6 scenarios (section 17).

Each builder assembles a complete DecisionInputs from the real Phase 4 and
Phase 5 engines running over synthetic price series and statements, so the
decision rules are tested against genuine engine output rather than against
hand-written stubs that could drift from the engines' actual shapes.

Nothing here is real market data and nothing here is ever served by the
application.
"""

import math
from dataclasses import replace
from datetime import date, timedelta
from typing import List, Optional, Sequence

from app.decision.inputs import (
    DecisionInputs,
    LiquidityContext,
    MarketContext,
    UserPreferences,
)
from app.fundamentals.metrics import growth_metrics, period_metrics
from app.fundamentals.quality import assess_quality
from app.fundamentals.redflags import detect_red_flags
from app.fundamentals.trends import analyse_trends
from app.fundamentals.valuation import assess_valuation
from app.news.analyze import CompanyContext, analyse_articles
from app.news.dedupe import group_events
from app.news.events import build_event_intelligence
from app.data.fundamentals_base import EventsFetchResult
from app.research.combined import FundamentalView, NewsView, fundamental_view, news_view
from app.technical.report import TechnicalReport, build_report
from tests.fixtures import financials as F
from tests.fixtures.market import make_series, surging_volumes

#: The last session every fixture series ends on, so freshness is deterministic.
TODAY = date(2026, 11, 29)

#: Benchmark returns the relative-strength signal is measured against. Passed by
#: default so the signal is exercised; pass benchmark_returns=None to withhold it.
BENCH_RETURNS = {"1d": 0.1, "1w": 0.5, "1m": 1.5, "3m": 4.0}


# --------------------------------------------------------------------------- #
# Price series shapes
# --------------------------------------------------------------------------- #
def rising(n: int = 320, drift: float = 0.0028, amp: float = 0.03, period: int = 22) -> List[float]:
    """A compounding uptrend with real swings, so structure is readable."""
    return [100 * ((1 + drift) ** i) * (1 + amp * math.sin(2 * math.pi * i / period)) for i in range(n)]


def falling(n: int = 320) -> List[float]:
    return rising(n, drift=-0.0028)


def ranging(n: int = 320, base: float = 500.0, amplitude: float = 18.0, period: int = 24) -> List[float]:
    return [base + amplitude * math.sin(2 * math.pi * i / period) for i in range(n)]


def breakout_series(n: int = 320) -> List[float]:
    """A long range, then a decisive break above it on the last few bars."""
    body = ranging(n - 6)
    high = max(body)
    tail = [high * (1 + 0.012 * (i + 1)) for i in range(6)]
    return body + tail


def pullback_series(n: int = 320) -> List[float]:
    """An uptrend that has eased back a few per cent from its high."""
    body = rising(n - 8)
    high = body[-1]
    return body + [high * (1 - 0.009 * (i + 1)) for i in range(8)]


# --------------------------------------------------------------------------- #
# Technical reports
# --------------------------------------------------------------------------- #
def technical(
    closes: Sequence[float],
    symbol: str = "TESTCO.NS",
    name: str = "TestCo Industries",
    volumes: Optional[Sequence[float]] = None,
    benchmark_returns: Optional[dict] = "default",
    today: date = TODAY,
) -> TechnicalReport:
    """A real Phase 4 report over a synthetic series, dated so it is fresh."""
    if benchmark_returns == "default":
        benchmark_returns = dict(BENCH_RETURNS)
    start = today - timedelta(days=len(closes) - 1)
    series = make_series(symbol, closes, name, volumes=volumes)
    # Bar is frozen, so the series is rebuilt rather than mutated: make_series
    # starts at its own fixed date and freshness checks must see a current
    # series, not a two-year-old one.
    series = replace(
        series,
        bars=[
            replace(bar, day=start + timedelta(days=index))
            for index, bar in enumerate(series.bars)
        ],
    )
    return build_report(series, benchmark_returns=benchmark_returns, today=today)


def strong_technical(**kw) -> TechnicalReport:
    n = kw.pop("n", 320)
    return technical(breakout_series(n), volumes=surging_volumes(n, 2_000_000.0, 2.6), today=kw.pop("today", TODAY), **kw)


def weak_volume_technical(**kw) -> TechnicalReport:
    """The same break, but on volume that is fading rather than surging."""
    n = kw.pop("n", 320)
    volumes = [2_000_000.0] * (n - 6) + [900_000.0] * 6
    return technical(breakout_series(n), volumes=volumes, **kw)


def pullback_technical(**kw) -> TechnicalReport:
    n = kw.pop("n", 320)
    return technical(pullback_series(n), volumes=[1_500_000.0] * n, **kw)


def clean_pullback_series(n: int = 320, pull_pct: float = 6.0, pull_bars: int = 8) -> List[float]:
    """An uptrend that has eased back far enough to leave a workable stop.

    These parameters were chosen because they produce a setup that survives
    every validation rule - a TRIGGERED pullback, levels that pass, risk/reward
    above threshold, and no critical objection from the critic. Without such a
    case the suite could only ever prove the engine says no.
    """
    body = [100 * ((1 + 0.002) ** i) * (1 + 0.03 * math.sin(2 * math.pi * i / 22)) for i in range(n - pull_bars)]
    high = body[-1]
    return body + [high * (1 - pull_pct / 100.0 * (i + 1) / pull_bars) for i in range(pull_bars)]


def clean_pullback_technical(**kw) -> TechnicalReport:
    n = kw.pop("n", 320)
    return technical(clean_pullback_series(n), volumes=[1_500_000.0] * n, **kw)


def downtrend_technical(**kw) -> TechnicalReport:
    n = kw.pop("n", 320)
    return technical(falling(n), volumes=[1_200_000.0] * n, **kw)


def range_technical(**kw) -> TechnicalReport:
    n = kw.pop("n", 320)
    return technical(ranging(n), volumes=[1_000_000.0] * n, **kw)


def thin_technical(**kw) -> TechnicalReport:
    """Too little history for swing structure - the degraded/insufficient path."""
    return technical(rising(25), volumes=[1_000_000.0] * 25, **kw)


def stale_technical(days_old: int = 14) -> TechnicalReport:
    """A report whose newest session is deliberately old."""
    return technical(breakout_series(320), today=TODAY - timedelta(days=days_old))


# --------------------------------------------------------------------------- #
# Fundamental and news views, from the real Phase 5 engines
# --------------------------------------------------------------------------- #
def fundamental(statements=None, symbol: str = "TESTCO.NS") -> FundamentalView:
    statements = statements if statements is not None else F.growing_company(symbol)
    trends = analyse_trends(statements)
    return fundamental_view(
        assess_quality(symbol, statements, trends),
        metrics=period_metrics(statements.latest),
        growth=growth_metrics(statements),
        valuation=assess_valuation(symbol, F.valuation_inputs(symbol=symbol), statements),
        red_flags=detect_red_flags(symbol, statements, trends),
    )


def weak_fundamental(symbol: str = "TESTCO.NS") -> FundamentalView:
    return fundamental(F.deteriorating_company(symbol), symbol)


def missing_fundamental(reason: str = "no financial statements were retrieved") -> FundamentalView:
    return FundamentalView(unavailable_reason=reason)


def news(headlines: Sequence[str] = (), events_days: Optional[int] = None) -> NewsView:
    context = CompanyContext(
        symbol="TESTCO", company_name="TestCo Industries",
        market_cap=70_000_000_000.0, annual_revenue=10_000_000_000.0,
    )
    grouped = group_events(
        analyse_articles([F.article(h, hours_ago=6 + i) for i, h in enumerate(headlines)], context)
    )
    return news_view(grouped, events(events_days), article_count=len(headlines))


def positive_news() -> NewsView:
    return news(["TestCo Industries bags Rs 1,200 crore order from NHAI"])


def negative_news() -> NewsView:
    return news(["SEBI issues show-cause notice to TestCo Industries over disclosure lapses"])


def missing_news(reason: str = "no news provider returned anything") -> NewsView:
    return NewsView(unavailable_reason=reason)


def events(days_away: Optional[int] = None):
    """A corporate-event feed, optionally with results N days out."""
    items = [] if days_away is None else [F.event("earnings", days_away)]
    return build_event_intelligence(
        EventsFetchResult(symbol="TESTCO.NS", events=items, source="test fixture"),
        today=TODAY,
    )


# --------------------------------------------------------------------------- #
# Market contexts
# --------------------------------------------------------------------------- #
def bull_market(**kw) -> MarketContext:
    base = dict(
        regime="bull", regime_label="Bullish Market", regime_score=0.45,
        regime_confidence=0.8, posture="aggressive",
        benchmark_name="NIFTY 50", benchmark_trend="bullish", benchmark_change_pct=0.6,
        breadth_advancing_pct=68.0, breadth_above_ema50_pct=71.0, breadth_source="Yahoo Finance",
        volatility_state="normal", volatility_percentile=42.0,
        sector_key="it", sector_name="IT", sector_rotation="leading",
        sector_rank=1, sector_count=11, sector_relative_strength_1m=4.2,
        as_of=TODAY,
    )
    base.update(kw)
    return MarketContext(**base)


def bear_market(**kw) -> MarketContext:
    base = dict(
        regime="strong_bear", regime_label="Strong Bear Market", regime_score=-0.72,
        regime_confidence=0.85, posture="defensive",
        benchmark_name="NIFTY 50", benchmark_trend="bearish", benchmark_change_pct=-1.2,
        breadth_advancing_pct=21.0, breadth_above_ema50_pct=18.0, breadth_source="Yahoo Finance",
        volatility_state="elevated", volatility_percentile=78.0,
        sector_key="it", sector_name="IT", sector_rotation="lagging",
        sector_rank=10, sector_count=11, sector_relative_strength_1m=-5.1,
        as_of=TODAY,
    )
    base.update(kw)
    return MarketContext(**base)


def neutral_market(**kw) -> MarketContext:
    base = dict(
        regime="neutral", regime_label="Neutral / Sideways", regime_score=0.05,
        regime_confidence=0.6, posture="selective",
        benchmark_name="NIFTY 50", benchmark_trend="neutral",
        breadth_advancing_pct=49.0, volatility_state="normal", volatility_percentile=50.0,
        sector_key="it", sector_name="IT", sector_rotation="improving",
        sector_rank=4, sector_count=11, sector_relative_strength_1m=0.8,
        as_of=TODAY,
    )
    base.update(kw)
    return MarketContext(**base)


def volatile_market(**kw) -> MarketContext:
    return bull_market(
        volatility_override=True, volatility_state="very high",
        volatility_percentile=93.0, posture="no_edge", **kw
    )


def unavailable_market(reason: str = "every index request failed") -> MarketContext:
    return MarketContext(unavailable_reason=reason)


def liquid(value: float = 600_000_000.0) -> LiquidityContext:
    return LiquidityContext(avg_traded_value_20d=value, avg_volume_20d=1_800_000.0)


def illiquid() -> LiquidityContext:
    return LiquidityContext(avg_traded_value_20d=2_000_000.0, avg_volume_20d=9_000.0)


# --------------------------------------------------------------------------- #
# Whole scenarios, matching the brief's examples in section 3
# --------------------------------------------------------------------------- #
def inputs(**kw) -> DecisionInputs:
    base = dict(
        symbol="TESTCO.NS", name="TestCo Industries", exchange="NSE", sector="IT",
        technical=strong_technical(), fundamental=fundamental(), news=positive_news(),
        events=events(None), market=bull_market(), liquidity=liquid(),
        preferences=UserPreferences(),
    )
    base.update(kw)
    return DecisionInputs(**base)


def scenario_a() -> DecisionInputs:
    """Bullish trend, volume confirms, strong sector, healthy fundamentals, no bad news."""
    return inputs()


def scenario_clean() -> DecisionInputs:
    """The one scenario in which every validation rule is satisfied."""
    return inputs(technical=clean_pullback_technical())


def scenario_b() -> DecisionInputs:
    """Breakout look, weak volume, deteriorating fundamentals, negative news."""
    return inputs(
        technical=weak_volume_technical(),
        fundamental=weak_fundamental(),
        news=negative_news(),
    )


def scenario_c() -> DecisionInputs:
    """Excellent setup, strongly bearish market."""
    return inputs(market=bear_market())


def scenario_event() -> DecisionInputs:
    """A good setup running straight into results."""
    return inputs(events=events(2), news=news([], events_days=2))


def scenario_no_data() -> DecisionInputs:
    return DecisionInputs(
        symbol="NODATA.NS", name=None,
        errors={"technical": "Yahoo returned no rows", "fundamentals": "no statements"},
        market=unavailable_market(),
    )
