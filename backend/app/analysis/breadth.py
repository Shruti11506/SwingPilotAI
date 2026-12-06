"""Market breadth, computed from index constituents.

No free provider publishes Indian advance/decline or "percent above EMA" feeds,
so these are calculated from the daily bars of the universe. Anything that
cannot be calculated is reported as unavailable with the reason - never zero,
because zero is a real breadth reading and "missing" is not.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from app.core.market_config import BREADTH_BANDS, BREADTH_EMA_PERIODS, FIFTY_TWO_WEEK_BARS
from app.analysis.indicators import ema
from app.data.base import Series


@dataclass
class BreadthResult:
    advancing: Optional[int] = None
    declining: Optional[int] = None
    unchanged: Optional[int] = None
    advance_decline_ratio: Optional[float] = None
    pct_above_ema: Dict[str, Optional[float]] = field(default_factory=dict)
    new_52w_highs: Optional[int] = None
    new_52w_lows: Optional[int] = None
    participation: str = "unavailable"
    participation_label: str = "Unavailable"
    score: Optional[float] = None
    universe_size: int = 0
    symbols_with_data: int = 0
    unavailable: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)


def _band(pct: float) -> tuple:
    for bound, key, label in BREADTH_BANDS:
        if pct >= bound:
            return key, label
    return BREADTH_BANDS[-1][1], BREADTH_BANDS[-1][2]


def compute_breadth(
    members: Dict[str, Series],
    universe_size: int,
    ema_periods: Sequence[int] = BREADTH_EMA_PERIODS,
) -> BreadthResult:
    result = BreadthResult(universe_size=universe_size, symbols_with_data=len(members))

    usable = [s for s in members.values() if len(s.bars) >= 2]
    if not usable:
        result.unavailable.append("No constituent price data was returned.")
        result.evidence.append(
            "Breadth needs daily bars for the index constituents; none were available."
        )
        return result

    # --- advance / decline -------------------------------------------------
    advancing = declining = unchanged = 0
    for series in usable:
        latest, previous = series.bars[-1].close, series.bars[-2].close
        if latest > previous:
            advancing += 1
        elif latest < previous:
            declining += 1
        else:
            unchanged += 1

    result.advancing = advancing
    result.declining = declining
    result.unchanged = unchanged
    result.advance_decline_ratio = (
        round(advancing / declining, 3) if declining else None
    )
    if declining == 0:
        result.evidence.append("Every stock with data advanced, so the A/D ratio is undefined.")

    # --- percent above each EMA -------------------------------------------
    for period in ema_periods:
        eligible = [s for s in usable if len(s.bars) >= period]
        if not eligible:
            result.pct_above_ema[f"ema{period}"] = None
            result.unavailable.append(
                f"Percent above EMA{period}: no constituent has {period} bars of history."
            )
            continue
        above = 0
        counted = 0
        for series in eligible:
            value = ema(series.closes, period)
            if value is None:
                continue
            counted += 1
            if series.bars[-1].close > value:
                above += 1
        result.pct_above_ema[f"ema{period}"] = (
            round(100.0 * above / counted, 1) if counted else None
        )

    # --- 52-week highs and lows -------------------------------------------
    eligible = [s for s in usable if len(s.bars) >= FIFTY_TWO_WEEK_BARS]
    if eligible:
        highs = lows = 0
        for series in eligible:
            window = series.bars[-FIFTY_TWO_WEEK_BARS:]
            latest = window[-1]
            if latest.high >= max(b.high for b in window):
                highs += 1
            if latest.low <= min(b.low for b in window):
                lows += 1
        result.new_52w_highs = highs
        result.new_52w_lows = lows
    else:
        result.unavailable.append(
            f"52-week highs/lows: no constituent has {FIFTY_TWO_WEEK_BARS} bars of history."
        )

    # --- participation classification -------------------------------------
    # Primary input is percent above EMA50; it answers "is the average stock in
    # an uptrend" better than a single day's advance/decline count.
    primary = result.pct_above_ema.get("ema50")
    if primary is None:
        primary = result.pct_above_ema.get("ema20")
    if primary is not None:
        key, label = _band(primary)
        result.participation = key
        result.participation_label = label
        result.score = round((primary - 50.0) / 50.0, 4)
        result.evidence.append(f"{primary:.1f}% of constituents trade above their EMA50.")
    else:
        result.evidence.append("Participation could not be classified: no EMA coverage.")

    total = advancing + declining + unchanged
    if total:
        result.evidence.append(
            f"{advancing} advancing, {declining} declining, {unchanged} unchanged "
            f"out of {total} constituents with data."
        )
    if len(members) < universe_size:
        result.evidence.append(
            f"Computed from {len(members)} of {universe_size} universe members; "
            f"the rest returned no data."
        )
    return result
