"""Rule evaluation against a window of OHLCV bars.

Each rule carries a left indicator, an operator, and a right side (a numeric
value or another indicator).  Evaluation is purely functional — no I/O, no
randomness, no look-ahead.  The only data visible to this module on day D is
bars[0..D], never bars[D+1..].

Supported indicators (pulled from app.analysis.indicators):
  price_close, price_open, price_high, price_low, price_volume,
  ema, sma, rsi, atr, macd_line, macd_signal, macd_hist,
  bb_upper, bb_mid, bb_lower, adx,
  relative_volume, historical_volatility, roc, gap_pct,
  crossover (indicator crosses above/below another),
  slope_pct, distance_pct, percentile_rank

Operators:
  >  <  >=  <=  ==  crosses_above  crosses_below  is_true
"""

from typing import Any, Dict, List, Optional

from app.analysis.indicators import (
    adx, atr_series, bollinger, crossover, distance_pct,
    ema_series, historical_volatility, macd,
    percentile_rank, relative_volume, roc,
    rsi_series, sma_series, slope_pct,
)
from app.data.base import Bar

# ---------------------------------------------------------------------------
# Indicator resolution
# ---------------------------------------------------------------------------

def _resolve_indicator(
    name: str,
    params: Dict[str, Any],
    bars: List[Bar],
) -> Optional[float]:
    """Return the most-recent value of the named indicator, or None if
    there is insufficient history.  bars is chronologically ordered, oldest
    first.  This function only inspects bars[0..len-1] — no look-ahead."""
    closes = [b.close for b in bars]
    highs  = [b.high  for b in bars]
    lows   = [b.low   for b in bars]
    vols   = [b.volume for b in bars]

    n = name.lower()

    if n == "price_close":
        return closes[-1] if closes else None
    if n == "price_open":
        return bars[-1].open if bars else None
    if n == "price_high":
        return bars[-1].high if bars else None
    if n == "price_low":
        return bars[-1].low if bars else None
    if n == "price_volume":
        v = bars[-1].volume if bars else None
        return float(v) if v is not None else None

    if n == "ema":
        period = int(params.get("period", 20))
        series = ema_series(closes, period)
        return series[-1] if series else None

    if n == "sma":
        period = int(params.get("period", 20))
        series = sma_series(closes, period)
        return series[-1] if series else None

    if n == "rsi":
        period = int(params.get("period", 14))
        series = rsi_series(closes, period)
        return series[-1] if series else None

    if n == "atr":
        period = int(params.get("period", 14))
        series = atr_series(highs, lows, closes, period)
        return series[-1] if series else None

    if n in ("macd_line", "macd_signal", "macd_hist"):
        fast   = int(params.get("fast", 12))
        slow   = int(params.get("slow", 26))
        signal = int(params.get("signal", 9))
        result = macd(closes, fast, slow, signal)
        if result is None:
            return None
        if n == "macd_line":
            return result[0]
        if n == "macd_signal":
            return result[1]
        return result[2]  # hist

    if n in ("bb_upper", "bb_mid", "bb_lower"):
        period = int(params.get("period", 20))
        std    = float(params.get("std", 2.0))
        result = bollinger(closes, period, std)
        if result is None:
            return None
        if n == "bb_upper":
            return result[0]
        if n == "bb_mid":
            return result[1]
        return result[2]

    if n == "adx":
        period = int(params.get("period", 14))
        result = adx(highs, lows, closes, period)
        return result

    if n == "relative_volume":
        period = int(params.get("period", 20))
        result = relative_volume(vols, period)
        return result

    if n == "historical_volatility":
        period = int(params.get("period", 20))
        result = historical_volatility(closes, period)
        return result

    if n == "roc":
        period = int(params.get("period", 10))
        result = roc(closes, period)
        return result

    if n == "gap_pct":
        from app.analysis.indicators import gap_pct as _gap_pct
        if len(bars) < 2:
            return None
        return _gap_pct(bars[-2].close, bars[-1].open)

    if n == "slope_pct":
        period = int(params.get("period", 10))
        return slope_pct(closes, period)

    if n == "distance_pct":
        period = int(params.get("period", 20))
        ref_name = params.get("ref", "sma")
        if ref_name == "sma":
            ref_series = sma_series(closes, period)
        elif ref_name == "ema":
            ref_series = ema_series(closes, period)
        else:
            return None
        if not ref_series:
            return None
        return distance_pct(closes[-1], ref_series[-1])

    if n == "percentile_rank":
        period = int(params.get("period", 52))
        return percentile_rank(closes, period)

    return None  # unknown indicator — not a crash, just None → condition fails


# ---------------------------------------------------------------------------
# Crossover helpers (require two consecutive values)
# ---------------------------------------------------------------------------

def _series_last2(
    name: str,
    params: Dict[str, Any],
    bars: List[Bar],
) -> tuple:
    """Return (prev_val, curr_val) for crossover detection."""
    if len(bars) < 2:
        return (None, None)
    curr = _resolve_indicator(name, params, bars)
    prev = _resolve_indicator(name, params, bars[:-1])
    return (prev, curr)


# ---------------------------------------------------------------------------
# Single-rule evaluation
# ---------------------------------------------------------------------------

def evaluate_rule(rule: Dict[str, Any], bars: List[Bar]) -> bool:
    """Evaluate one strategy rule against the current bar window.
    Returns True if the condition is met, False otherwise (including when
    any value is None / insufficient history).
    """
    left = _resolve_indicator(
        rule["left_indicator"], rule.get("left_params", {}), bars
    )

    op = rule["operator"]

    # --- crossover operators need prev values on both sides ---
    if op in ("crosses_above", "crosses_below"):
        prev_left, curr_left = _series_last2(
            rule["left_indicator"], rule.get("left_params", {}), bars
        )
        if rule.get("right_type", "value") == "indicator":
            prev_right, curr_right = _series_last2(
                rule["right_indicator"], rule.get("right_params", {}), bars
            )
        else:
            v = rule.get("right_value")
            prev_right = curr_right = float(v) if v is not None else None

        if any(x is None for x in (prev_left, curr_left, prev_right, curr_right)):
            return False
        result = crossover(
            [prev_left, curr_left],  # type: ignore[arg-type]
            [prev_right, curr_right],  # type: ignore[arg-type]
        )
        if result is None:
            return False
        return result if op == "crosses_above" else not result

    # --- is_true operator (for boolean indicators) ---
    if op == "is_true":
        return bool(left)

    # --- standard comparison operators ---
    if left is None:
        return False

    if rule.get("right_type", "value") == "indicator":
        right = _resolve_indicator(
            rule["right_indicator"], rule.get("right_params", {}), bars
        )
    else:
        v = rule.get("right_value")
        right = float(v) if v is not None else None

    if right is None:
        return False

    if op == ">":
        return left > right
    if op == "<":
        return left < right
    if op == ">=":
        return left >= right
    if op == "<=":
        return left <= right
    if op == "==":
        return abs(left - right) < 1e-9
    return False


# ---------------------------------------------------------------------------
# Entry / exit signal aggregation
# ---------------------------------------------------------------------------

def check_entry(
    entry_rules: List[Dict[str, Any]],
    logic: str,
    bars: List[Bar],
) -> tuple:
    """Return (signal: bool, matched_labels: str)."""
    if not entry_rules:
        return False, ""
    results = [(evaluate_rule(r, bars), r.get("label", "")) for r in entry_rules]
    if logic == "OR":
        signal = any(ok for ok, _ in results)
    else:  # AND
        signal = all(ok for ok, _ in results)
    matched = "; ".join(lbl for ok, lbl in results if ok and lbl)
    return signal, matched


def check_exit(
    exit_rules: List[Dict[str, Any]],
    logic: str,
    bars: List[Bar],
) -> tuple:
    """Return (signal: bool, matched_labels: str)."""
    return check_entry(exit_rules, logic, bars)
