"""Profile F: user-combined criteria.

Only criteria that can be evaluated from data the provider actually supplies are
offered. Anything unsupported is absent rather than shown as a dead control.
"""

from dataclasses import dataclass
from typing import List, Optional

from app.scanner.metrics import StockMetrics
from app.scanner.profiles import Criterion, CriterionOutcome, ScanProfile
from app.scanner.profiles import DEFAULT_CUSTOM_WEIGHTS


@dataclass
class CustomCriteria:
    price_above_ema20: Optional[bool] = None
    price_above_ema50: Optional[bool] = None
    ema20_above_ema50: Optional[bool] = None
    rsi_min: Optional[float] = None
    rsi_max: Optional[float] = None
    relative_strength_min: Optional[float] = None
    relative_volume_min: Optional[float] = None
    atr_pct_max: Optional[float] = None
    within_pct_of_52w_high: Optional[float] = None
    min_traded_value: Optional[float] = None
    trend_in: Optional[List[str]] = None

    def is_empty(self) -> bool:
        return all(getattr(self, f) is None for f in self.__dataclass_fields__)


def _flag(actual: Optional[bool], wanted: bool, label: str) -> CriterionOutcome:
    if actual is None:
        return CriterionOutcome(None, f"{label} could not be evaluated.")
    return CriterionOutcome(actual is wanted, f"{label}: {'yes' if actual else 'no'}.")


def build_custom_profile(criteria: CustomCriteria) -> ScanProfile:
    built: List[Criterion] = []

    if criteria.price_above_ema20 is not None:
        want = criteria.price_above_ema20
        built.append(Criterion(
            "price_above_ema20",
            f"Price {'above' if want else 'below'} EMA20",
            lambda m, w=want: _flag(m.above_ema20, w, "Price above EMA20"),
        ))
    if criteria.price_above_ema50 is not None:
        want = criteria.price_above_ema50
        built.append(Criterion(
            "price_above_ema50",
            f"Price {'above' if want else 'below'} EMA50",
            lambda m, w=want: _flag(m.above_ema50, w, "Price above EMA50"),
        ))
    if criteria.ema20_above_ema50 is not None:
        want = criteria.ema20_above_ema50
        def _ema_cross(m: StockMetrics, w=want) -> CriterionOutcome:
            if m.ema20 is None or m.ema50 is None:
                return CriterionOutcome(None, "EMA20/EMA50 unavailable.")
            actual = m.ema20 > m.ema50
            return CriterionOutcome(actual is w, f"EMA20 {'above' if actual else 'below'} EMA50.")
        built.append(Criterion("ema20_above_ema50", "EMA20 above EMA50", _ema_cross))

    if criteria.rsi_min is not None or criteria.rsi_max is not None:
        lo, hi = criteria.rsi_min, criteria.rsi_max
        def _rsi_band(m: StockMetrics, lo=lo, hi=hi) -> CriterionOutcome:
            if m.rsi14 is None:
                return CriterionOutcome(None, "RSI unavailable.")
            ok = (lo is None or m.rsi14 >= lo) and (hi is None or m.rsi14 <= hi)
            return CriterionOutcome(ok, f"RSI {m.rsi14:.1f} (band {lo or '−'}–{hi or '−'}).")
        built.append(Criterion("rsi_band", "RSI inside range", _rsi_band))

    if criteria.relative_strength_min is not None:
        threshold = criteria.relative_strength_min
        def _rs(m: StockMetrics, t=threshold) -> CriterionOutcome:
            rs = m.relative_strength.get("1m")
            if rs is None:
                return CriterionOutcome(None, "Relative strength unavailable.")
            return CriterionOutcome(rs >= t, f"Relative strength {rs:+.2f}% (min {t}%).")
        built.append(Criterion("relative_strength_min", "Relative strength above threshold", _rs))

    if criteria.relative_volume_min is not None:
        threshold = criteria.relative_volume_min
        def _rv(m: StockMetrics, t=threshold) -> CriterionOutcome:
            if m.relative_volume is None:
                return CriterionOutcome(None, "Relative volume unavailable.")
            return CriterionOutcome(m.relative_volume >= t, f"Volume {m.relative_volume:.2f}x (min {t}x).")
        built.append(Criterion("relative_volume_min", "Volume above average", _rv))

    if criteria.atr_pct_max is not None:
        threshold = criteria.atr_pct_max
        def _atr(m: StockMetrics, t=threshold) -> CriterionOutcome:
            if m.atr_pct is None:
                return CriterionOutcome(None, "ATR unavailable.")
            return CriterionOutcome(m.atr_pct <= t, f"ATR {m.atr_pct:.2f}% (max {t}%).")
        built.append(Criterion("atr_pct_max", "ATR below threshold", _atr))

    if criteria.within_pct_of_52w_high is not None:
        threshold = criteria.within_pct_of_52w_high
        def _near_high(m: StockMetrics, t=threshold) -> CriterionOutcome:
            if m.pct_from_52w_high is None:
                return CriterionOutcome(None, "52-week range unavailable.")
            return CriterionOutcome(
                m.pct_from_52w_high >= -abs(t),
                f"{m.pct_from_52w_high:+.2f}% from the 52-week high (within {t}%).",
            )
        built.append(Criterion("within_pct_of_52w_high", "Near 52-week high", _near_high))

    if criteria.min_traded_value is not None:
        threshold = criteria.min_traded_value
        def _value(m: StockMetrics, t=threshold) -> CriterionOutcome:
            if m.avg_traded_value20 is None:
                return CriterionOutcome(None, "Traded value unavailable.")
            return CriterionOutcome(
                m.avg_traded_value20 >= t,
                f"₹{m.avg_traded_value20:,.0f} average traded value (min ₹{t:,.0f}).",
            )
        built.append(Criterion("min_traded_value", "Minimum traded value", _value))

    if criteria.trend_in:
        allowed = list(criteria.trend_in)
        def _trend(m: StockMetrics, a=allowed) -> CriterionOutcome:
            if m.trend is None:
                return CriterionOutcome(None, "Trend unavailable.")
            return CriterionOutcome(m.trend in a, f"Trend is {m.trend_label}.")
        built.append(Criterion("trend_in", "Trend is one of the selected", _trend))

    return ScanProfile(
        key="custom",
        name="Custom Scanner",
        description="Your own combination of supported criteria.",
        caveat="Only criteria the data provider can actually support are offered.",
        criteria=built,
        weights=dict(DEFAULT_CUSTOM_WEIGHTS),
    )


SUPPORTED_CUSTOM_CRITERIA = [
    {"key": "price_above_ema20", "label": "Price above EMA 20", "type": "boolean"},
    {"key": "price_above_ema50", "label": "Price above EMA 50", "type": "boolean"},
    {"key": "ema20_above_ema50", "label": "EMA 20 above EMA 50", "type": "boolean"},
    {"key": "rsi_min", "label": "RSI at least", "type": "number", "min": 0, "max": 100},
    {"key": "rsi_max", "label": "RSI at most", "type": "number", "min": 0, "max": 100},
    {"key": "relative_strength_min", "label": "Relative strength vs NIFTY at least (%)", "type": "number"},
    {"key": "relative_volume_min", "label": "Volume versus 20-day average at least (x)", "type": "number"},
    {"key": "atr_pct_max", "label": "ATR at most (% of price)", "type": "number"},
    {"key": "within_pct_of_52w_high", "label": "Within this % of the 52-week high", "type": "number"},
    {"key": "min_traded_value", "label": "Minimum average traded value (₹)", "type": "number"},
    {"key": "trend_in", "label": "Trend is one of", "type": "multi",
     "options": ["strong_bullish", "bullish", "neutral", "bearish", "strong_bearish"]},
]
