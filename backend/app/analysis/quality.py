"""Candle hygiene and data-quality assessment (Phase 4, section 4).

Raw provider output is not trusted: this module removes what is unusable, reports
what it removed, and states plainly what cannot be calculated. It never repairs a
gap by inventing a candle.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from math import isfinite
from typing import List, Optional, Sequence, Tuple

from app.data.base import Bar

#: Below this, almost nothing meaningful can be computed.
MIN_BARS_ANY = 2
#: EMA200 and 52-week statistics need roughly a year.
MIN_BARS_FULL = 200


@dataclass
class DataQuality:
    status: str = "ok"                 # ok | degraded | insufficient | unusable
    bars_in: int = 0
    bars_out: int = 0
    dropped_invalid: int = 0
    dropped_duplicate: int = 0
    gaps_detected: int = 0
    first_day: Optional[date] = None
    last_day: Optional[date] = None
    age_days: Optional[int] = None
    stale: bool = False
    issues: List[str] = field(default_factory=list)
    cannot_calculate: List[str] = field(default_factory=list)

    @property
    def usable(self) -> bool:
        return self.status in ("ok", "degraded")


def _valid(bar: Bar) -> bool:
    """A candle is usable only if every price is finite, positive and consistent."""
    values = (bar.open, bar.high, bar.low, bar.close)
    if any(v is None or not isfinite(v) or v <= 0 for v in values):
        return False
    if bar.high < bar.low:
        return False
    # The close and open must sit inside the day's range.
    if not (bar.low <= bar.close <= bar.high):
        return False
    if not (bar.low <= bar.open <= bar.high):
        return False
    if bar.volume is not None and (not isfinite(bar.volume) or bar.volume < 0):
        return False
    return True


def clean_bars(
    bars: Sequence[Bar],
    max_staleness_days: int = 7,
    today: Optional[date] = None,
) -> Tuple[List[Bar], DataQuality]:
    """Return (usable bars, quality report). Nothing is interpolated."""
    quality = DataQuality(bars_in=len(bars))
    today = today or datetime.now(timezone.utc).date()

    if not bars:
        quality.status = "unusable"
        quality.issues.append("The provider returned no candles.")
        quality.cannot_calculate.append("Every indicator: there is no price data.")
        return [], quality

    ordered = sorted(bars, key=lambda b: b.day)

    cleaned: List[Bar] = []
    seen_days: set = set()
    for bar in ordered:
        if not _valid(bar):
            quality.dropped_invalid += 1
            continue
        if bar.day in seen_days:
            # Keep the first occurrence; a duplicated session is a provider defect.
            quality.dropped_duplicate += 1
            continue
        seen_days.add(bar.day)
        cleaned.append(bar)

    quality.bars_out = len(cleaned)
    if quality.dropped_invalid:
        quality.issues.append(
            f"{quality.dropped_invalid} candle(s) dropped: non-finite, non-positive or "
            f"internally inconsistent prices."
        )
    if quality.dropped_duplicate:
        quality.issues.append(
            f"{quality.dropped_duplicate} duplicate session(s) removed."
        )

    if not cleaned:
        quality.status = "unusable"
        quality.issues.append("No candle survived validation.")
        quality.cannot_calculate.append("Every indicator: no usable price data.")
        return [], quality

    quality.first_day = cleaned[0].day
    quality.last_day = cleaned[-1].day
    quality.age_days = (today - cleaned[-1].day).days
    quality.stale = quality.age_days > max_staleness_days
    if quality.stale:
        quality.issues.append(
            f"Latest candle is {quality.age_days} days old (limit {max_staleness_days}); "
            f"the symbol may be suspended, delisted or simply not traded recently."
        )

    # A calendar gap longer than a long weekend is worth reporting, not repairing.
    for previous, current in zip(cleaned, cleaned[1:]):
        if (current.day - previous.day).days > 5:
            quality.gaps_detected += 1
    if quality.gaps_detected:
        quality.issues.append(
            f"{quality.gaps_detected} gap(s) longer than five calendar days. Missing "
            f"sessions are left as gaps; no candles are synthesised to fill them."
        )

    # A split or bonus that the provider has not adjusted shows up as a jump no
    # ordinary session produces. Flagged, never silently "corrected".
    for previous, current in zip(cleaned, cleaned[1:]):
        if previous.close > 0:
            move = abs(current.close - previous.close) / previous.close
            if move > 0.35:
                quality.issues.append(
                    f"Price moved {move * 100:.0f}% between {previous.day} and "
                    f"{current.day}. This can be an unadjusted corporate action rather "
                    f"than a real move; indicator values around that date may be distorted."
                )
                break

    if len(cleaned) < MIN_BARS_ANY:
        quality.status = "insufficient"
        quality.cannot_calculate.append(
            f"Nearly every indicator: {len(cleaned)} candle(s) available."
        )
    elif len(cleaned) < MIN_BARS_FULL:
        quality.status = "degraded"
        quality.cannot_calculate.append(
            f"200-period averages and 52-week statistics: {len(cleaned)} candles "
            f"available, {MIN_BARS_FULL} needed."
        )
    elif quality.stale or quality.dropped_invalid or quality.gaps_detected:
        quality.status = "degraded"

    return cleaned, quality
