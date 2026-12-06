"""Scan profiles.

A profile is a named set of criteria plus the ranking weights that suit it.
Each criterion returns True (met), False (not met) or None (cannot be evaluated
because the data is missing) - the three are never collapsed into two.

Profiles are data, not code paths: adding one means adding an entry here.
"""

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from app.scanner.metrics import StockMetrics

CriterionFn = Callable[[StockMetrics], "CriterionOutcome"]


@dataclass
class CriterionOutcome:
    passed: Optional[bool]
    detail: str


@dataclass
class Criterion:
    key: str
    label: str
    evaluate: CriterionFn
    #: A required criterion that is not met disqualifies the candidate.
    required: bool = True


@dataclass
class CriterionResult:
    key: str
    label: str
    passed: Optional[bool]
    detail: str
    required: bool


@dataclass
class ScanProfile:
    key: str
    name: str
    description: str
    criteria: List[Criterion]
    weights: Dict[str, float] = field(default_factory=dict)
    caveat: str = ""

    def evaluate(self, m: StockMetrics) -> List[CriterionResult]:
        out: List[CriterionResult] = []
        for c in self.criteria:
            outcome = c.evaluate(m)
            out.append(
                CriterionResult(c.key, c.label, outcome.passed, outcome.detail, c.required)
            )
        return out


# --- small helpers ----------------------------------------------------------
def _unknown(what: str) -> CriterionOutcome:
    return CriterionOutcome(None, f"{what} could not be calculated from available data.")


def _fmt(value: Optional[float], suffix: str = "") -> str:
    return "unknown" if value is None else f"{value:,.2f}{suffix}"


# --- individual criteria -----------------------------------------------------
def c_uptrend(m: StockMetrics) -> CriterionOutcome:
    if m.trend is None:
        return _unknown("Trend")
    ok = m.trend in ("bullish", "strong_bullish")
    return CriterionOutcome(ok, f"Trend is {m.trend_label}.")


def c_above_ema50(m: StockMetrics) -> CriterionOutcome:
    if m.above_ema50 is None:
        return _unknown("EMA50")
    return CriterionOutcome(
        m.above_ema50,
        f"Price {_fmt(m.price)} is {'above' if m.above_ema50 else 'below'} EMA50 {_fmt(m.ema50)}.",
    )


def c_ema_alignment(m: StockMetrics) -> CriterionOutcome:
    if m.ema_aligned is None:
        return _unknown("Moving-average alignment")
    return CriterionOutcome(
        m.ema_aligned,
        "Moving averages stacked bullishly (20 > 50 > 200)."
        if m.ema_aligned
        else "Moving averages are not stacked bullishly.",
    )


def c_relative_strength(m: StockMetrics) -> CriterionOutcome:
    rs = m.relative_strength.get("1m")
    if rs is None:
        return _unknown("Relative strength")
    return CriterionOutcome(
        rs > 0,
        f"{'Outperforming' if rs > 0 else 'Underperforming'} the benchmark by {rs:+.2f}% over a month.",
    )


def c_rs_improving(m: StockMetrics) -> CriterionOutcome:
    week, month = m.relative_strength.get("1w"), m.relative_strength.get("1m")
    if week is None or month is None:
        return _unknown("Relative-strength trend")
    improving = week > 0 and month > 0
    return CriterionOutcome(
        improving,
        f"Relative strength {week:+.2f}% over a week and {month:+.2f}% over a month.",
    )


def c_near_52w_high(m: StockMetrics) -> CriterionOutcome:
    if m.pct_from_52w_high is None:
        return _unknown("52-week range")
    near = m.pct_from_52w_high > -8.0
    return CriterionOutcome(
        near, f"Price is {m.pct_from_52w_high:+.2f}% from its 52-week high."
    )


def c_near_resistance(m: StockMetrics) -> CriterionOutcome:
    if m.distance_to_resistance_pct is None:
        return CriterionOutcome(
            True, "No overhead resistance zone was found in the lookback window."
        )
    close = 0 < m.distance_to_resistance_pct <= 6.0
    return CriterionOutcome(
        close,
        f"Nearest resistance is {m.distance_to_resistance_pct:+.2f}% away.",
    )


def c_volume_expansion(m: StockMetrics) -> CriterionOutcome:
    if m.relative_volume is None:
        return _unknown("Relative volume")
    return CriterionOutcome(
        m.relative_volume >= 1.2,
        f"Volume is {m.relative_volume:.2f}x its 20-day average.",
    )


def c_volume_surge(m: StockMetrics) -> CriterionOutcome:
    if m.relative_volume is None:
        return _unknown("Relative volume")
    return CriterionOutcome(
        m.relative_volume >= 2.0,
        f"Volume is {m.relative_volume:.2f}x its 20-day average.",
    )


def c_price_supported_by_volume(m: StockMetrics) -> CriterionOutcome:
    if m.relative_volume is None or m.change_pct is None:
        return _unknown("Volume-confirmed price move")
    ok = m.relative_volume >= 1.5 and m.change_pct > 0
    return CriterionOutcome(
        ok,
        f"Price {m.change_pct:+.2f}% on {m.relative_volume:.2f}x average volume.",
    )


def c_momentum_positive(m: StockMetrics) -> CriterionOutcome:
    if m.momentum_pct is None:
        return _unknown("Momentum")
    return CriterionOutcome(m.momentum_pct > 0, f"20-day change is {m.momentum_pct:+.2f}%.")


def c_rsi_healthy(m: StockMetrics) -> CriterionOutcome:
    if m.rsi14 is None:
        return _unknown("RSI")
    ok = 45.0 <= m.rsi14 <= 75.0
    return CriterionOutcome(
        ok, f"RSI is {m.rsi14:.1f} ({'inside' if ok else 'outside'} the 45-75 band)."
    )


def c_rsi_not_overbought(m: StockMetrics) -> CriterionOutcome:
    if m.rsi14 is None:
        return _unknown("RSI")
    return CriterionOutcome(m.rsi14 < 80.0, f"RSI is {m.rsi14:.1f}.")


def c_healthy_pullback(m: StockMetrics) -> CriterionOutcome:
    if m.pullback_from_recent_high_pct is None:
        return _unknown("Pullback depth")
    depth = m.pullback_from_recent_high_pct
    ok = -12.0 <= depth <= -2.0
    return CriterionOutcome(
        ok,
        f"Price is {depth:+.2f}% from its recent high "
        f"({'a healthy pullback' if ok else 'not in the 2-12% pullback band'}).",
    )


def c_pullback_holding_support(m: StockMetrics) -> CriterionOutcome:
    if m.above_ema50 is None:
        return _unknown("EMA50 support")
    return CriterionOutcome(
        m.above_ema50,
        "Pullback is still holding above EMA50."
        if m.above_ema50
        else "Pullback has broken below EMA50.",
    )


def c_structure_intact(m: StockMetrics) -> CriterionOutcome:
    if m.structure is None:
        return _unknown("Price structure")
    ok = m.structure == "higher_highs_higher_lows"
    return CriterionOutcome(ok, f"Structure reads as {m.structure.replace('_', ' ')}.")


def c_moderate_volatility(m: StockMetrics) -> CriterionOutcome:
    if m.atr_pct is None:
        return _unknown("ATR")
    ok = m.atr_pct <= 5.0
    return CriterionOutcome(ok, f"ATR is {m.atr_pct:.2f}% of price.")


def c_low_volatility(m: StockMetrics) -> CriterionOutcome:
    if m.atr_pct is None:
        return _unknown("ATR")
    ok = m.atr_pct <= 3.0
    return CriterionOutcome(ok, f"ATR is {m.atr_pct:.2f}% of price.")


def c_defined_invalidation(m: StockMetrics) -> CriterionOutcome:
    """A low-risk setup needs a stop that is close enough to be worth taking."""
    if m.distance_to_support_pct is None or m.atr_pct is None:
        return _unknown("Distance to invalidation")
    distance = abs(m.distance_to_support_pct)
    ok = distance <= 8.0
    return CriterionOutcome(
        ok,
        f"Nearest support is {distance:.2f}% below price "
        f"({distance / m.atr_pct:.1f} ATRs away)." if m.atr_pct else "",
    )


def c_liquid(m: StockMetrics) -> CriterionOutcome:
    if m.avg_traded_value20 is None:
        return _unknown("Traded value")
    ok = m.avg_traded_value20 >= 100_000_000
    return CriterionOutcome(
        ok, f"20-day average traded value is ₹{m.avg_traded_value20:,.0f}."
    )


# --- the profiles -------------------------------------------------------------
PROFILES: Dict[str, ScanProfile] = {
    "momentum_breakout": ScanProfile(
        key="momentum_breakout",
        name="Momentum Breakout",
        description=(
            "Stocks in an established uptrend pressing against resistance with volume "
            "and relative strength behind them."
        ),
        caveat=(
            "A rise alone is not a breakout: resistance proximity, volume expansion and "
            "relative strength must all agree."
        ),
        criteria=[
            Criterion("uptrend", "Established uptrend", c_uptrend),
            Criterion("ema_alignment", "Moving averages aligned", c_ema_alignment),
            Criterion("near_resistance", "Pressing against resistance", c_near_resistance),
            Criterion("volume_expansion", "Volume expanding", c_volume_expansion),
            Criterion("relative_strength", "Stronger than the index", c_relative_strength),
            Criterion("rsi_not_overbought", "RSI not extreme", c_rsi_not_overbought, required=False),
            Criterion("moderate_volatility", "Volatility manageable", c_moderate_volatility, required=False),
        ],
        weights={
            "trend_strength": 0.20,
            "relative_strength": 0.20,
            "breakout_proximity": 0.20,
            "volume_confirmation": 0.15,
            "momentum": 0.10,
            "liquidity": 0.08,
            "volatility_suitability": 0.07,
        },
    ),
    "pullback": ScanProfile(
        key="pullback",
        name="Trend Continuation / Pullback",
        description=(
            "Uptrends that have paused and pulled back toward support without breaking "
            "structure."
        ),
        caveat="A pullback is only interesting while the larger uptrend is intact.",
        criteria=[
            Criterion("uptrend", "Established uptrend", c_uptrend),
            Criterion("above_ema50", "Above EMA50", c_above_ema50),
            Criterion("healthy_pullback", "Pullback of 2-12%", c_healthy_pullback),
            Criterion("holding_support", "Holding above support", c_pullback_holding_support),
            Criterion("relative_strength", "Stronger than the index", c_relative_strength),
            Criterion("rsi_healthy", "RSI in the 45-75 band", c_rsi_healthy, required=False),
        ],
        weights={
            "trend_strength": 0.25,
            "price_structure": 0.20,
            "relative_strength": 0.20,
            "volatility_suitability": 0.15,
            "liquidity": 0.10,
            "momentum": 0.10,
        },
    ),
    "relative_strength": ScanProfile(
        key="relative_strength",
        name="Relative Strength Leaders",
        description="Stocks outperforming NIFTY over both one week and one month.",
        caveat="Relative strength is measured against the benchmark index only.",
        criteria=[
            Criterion("rs_improving", "Outperforming over week and month", c_rs_improving),
            Criterion("uptrend", "Established uptrend", c_uptrend),
            Criterion("structure", "Higher highs and higher lows", c_structure_intact, required=False),
            Criterion("momentum", "Positive momentum", c_momentum_positive),
            Criterion("near_52w_high", "Near its 52-week high", c_near_52w_high, required=False),
        ],
        weights={
            "relative_strength": 0.35,
            "trend_strength": 0.20,
            "momentum": 0.15,
            "price_structure": 0.15,
            "liquidity": 0.08,
            "volatility_suitability": 0.07,
        },
    ),
    "volume_expansion": ScanProfile(
        key="volume_expansion",
        name="Volume Expansion",
        description="Unusual volume with price confirmation and a trend behind it.",
        caveat=(
            "Volume expansion alone is not a signal; it is only meaningful alongside "
            "price direction and trend context."
        ),
        criteria=[
            Criterion("volume_surge", "Volume at least 2x average", c_volume_surge),
            Criterion("price_confirms", "Price move confirmed by volume", c_price_supported_by_volume),
            Criterion("uptrend", "Trend context", c_uptrend, required=False),
            Criterion("liquid", "Genuinely liquid", c_liquid),
        ],
        weights={
            "volume_confirmation": 0.35,
            "momentum": 0.20,
            "trend_strength": 0.15,
            "liquidity": 0.15,
            "relative_strength": 0.15,
        },
    ),
    "low_risk": ScanProfile(
        key="low_risk",
        name="Low-Risk Swing Candidates",
        description=(
            "Liquid, structured trends with contained volatility and a nearby level "
            "that would invalidate the idea."
        ),
        caveat=(
            "Low volatility alone does not make a stock low risk: structure, liquidity "
            "and a defined invalidation level are all required."
        ),
        criteria=[
            Criterion("liquid", "Genuinely liquid", c_liquid),
            Criterion("uptrend", "Established uptrend", c_uptrend),
            Criterion("structure", "Higher highs and higher lows", c_structure_intact),
            Criterion("low_volatility", "ATR at most 3%", c_low_volatility),
            Criterion("invalidation", "Invalidation level within reach", c_defined_invalidation),
            Criterion("rsi_healthy", "RSI in the 45-75 band", c_rsi_healthy, required=False),
        ],
        weights={
            "volatility_suitability": 0.25,
            "liquidity": 0.20,
            "price_structure": 0.20,
            "trend_strength": 0.20,
            "relative_strength": 0.15,
        },
    ),
}

DEFAULT_CUSTOM_WEIGHTS: Dict[str, float] = {
    "trend_strength": 0.20,
    "relative_strength": 0.20,
    "momentum": 0.15,
    "volume_confirmation": 0.15,
    "price_structure": 0.10,
    "liquidity": 0.10,
    "volatility_suitability": 0.10,
}


def get_profile(key: str) -> Optional[ScanProfile]:
    return PROFILES.get(key)


def list_profiles() -> List[ScanProfile]:
    return list(PROFILES.values())
