"""Volatility and market risk.

Direction and volatility are independent: nothing here implies a bearish market
just because volatility is high.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from app.core.market_config import ATR_PERIOD, HISTORICAL_VOL_WINDOW, VOLATILITY_BANDS
from app.analysis.indicators import (
    atr,
    daily_range_pct,
    gap_pct,
    historical_volatility,
    percentile_rank,
)
from app.data.base import Bar


@dataclass
class VolatilityResult:
    classification: str = "unavailable"
    label: str = "Unavailable"
    atr_value: Optional[float] = None
    atr_pct: Optional[float] = None
    historical_vol_pct: Optional[float] = None
    percentile: Optional[float] = None
    daily_range_pct: Optional[float] = None
    gap_pct: Optional[float] = None
    vix: Optional[float] = None
    vix_change_pct: Optional[float] = None
    implication: str = ""
    evidence: List[str] = field(default_factory=list)
    unavailable: List[str] = field(default_factory=list)


_IMPLICATIONS = {
    "low": (
        "Ranges are narrow. Stops sit closer, position sizes can be larger for the "
        "same rupee risk, but breakouts may lack follow-through."
    ),
    "normal": (
        "Typical conditions. Standard stop distances and position sizing apply."
    ),
    "elevated": (
        "Ranges are wider than usual. Stops need more room, which means smaller "
        "positions for the same rupee risk."
    ),
    "high": (
        "Large daily swings. Risk per trade should be reduced; ordinary stop "
        "distances are likely to be hit by noise alone."
    ),
    "extreme": (
        "Exceptional volatility. Position sizing should be cut sharply or new "
        "entries deferred. This says nothing about direction."
    ),
}


def _band(percentile: float) -> tuple:
    key, label = VOLATILITY_BANDS[0][1], VOLATILITY_BANDS[0][2]
    for bound, k, l in VOLATILITY_BANDS:
        if percentile >= bound:
            key, label = k, l
    return key, label


def analyse_volatility(
    bars: Sequence[Bar],
    vix_bars: Optional[Sequence[Bar]] = None,
    lookback: int = 252,
) -> VolatilityResult:
    result = VolatilityResult()

    if len(bars) < ATR_PERIOD + 2:
        result.unavailable.append(
            f"Volatility needs at least {ATR_PERIOD + 2} daily bars; got {len(bars)}."
        )
        return result

    latest = bars[-1]
    previous = bars[-2] if len(bars) > 1 else None

    result.atr_value = atr(bars, ATR_PERIOD)
    if result.atr_value is not None and latest.close:
        result.atr_pct = round(result.atr_value / latest.close * 100.0, 3)
    result.historical_vol_pct = historical_volatility(
        [b.close for b in bars], HISTORICAL_VOL_WINDOW
    )
    result.daily_range_pct = daily_range_pct(latest)
    result.gap_pct = gap_pct(latest, previous)

    # Rank today's ATR% against its own history, so the bands adapt to the
    # instrument instead of using fixed numbers that suit only one market.
    history: List[float] = []
    window = bars[-lookback:] if len(bars) > lookback else list(bars)
    for i in range(ATR_PERIOD + 1, len(window)):
        value = atr(window[: i + 1], ATR_PERIOD)
        close = window[i].close
        if value is not None and close:
            history.append(value / close * 100.0)

    if result.atr_pct is not None and len(history) >= 30:
        result.percentile = percentile_rank(result.atr_pct, history)
        if result.percentile is not None:
            key, label = _band(result.percentile)
            result.classification, result.label = key, label
            result.implication = _IMPLICATIONS[key]
            result.evidence.append(
                f"ATR is {result.atr_pct:.2f}% of price, in the {result.percentile:.0f}th "
                f"percentile of the last {len(history)} sessions."
            )
    else:
        result.unavailable.append(
            "Not enough history to rank volatility against its own range."
        )

    if result.historical_vol_pct is not None:
        result.evidence.append(
            f"{HISTORICAL_VOL_WINDOW}-day annualised volatility is "
            f"{result.historical_vol_pct:.1f}%."
        )

    if vix_bars:
        result.vix = vix_bars[-1].close
        if len(vix_bars) > 1 and vix_bars[-2].close:
            result.vix_change_pct = round(
                (vix_bars[-1].close - vix_bars[-2].close) / vix_bars[-2].close * 100.0, 2
            )
        result.evidence.append(
            f"India VIX at {result.vix:.2f}"
            + (f" ({result.vix_change_pct:+.2f}% on the day)." if result.vix_change_pct is not None else ".")
        )
    else:
        result.unavailable.append("India VIX data was not available from the provider.")

    return result
