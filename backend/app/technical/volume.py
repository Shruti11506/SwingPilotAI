"""Volume analysis (section 8).

Volume expansion is never called bullish on its own: direction of price comes
first, and volume either confirms it or does not.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from app.analysis.indicators import average_volume, pct_change, relative_volume
from app.data.base import Bar

BANDS = [
    (2.0, "strong_expansion", "Strong volume expansion"),
    (1.3, "above_average", "Above-average volume"),
    (0.8, "normal", "Normal volume"),
    (0.5, "below_average", "Below-average volume"),
    (0.0, "contraction", "Volume contraction"),
]


@dataclass
class VolumeResult:
    classification: str = "unavailable"
    label: str = "Unavailable"
    current: Optional[float] = None
    average20: Optional[float] = None
    average50: Optional[float] = None
    relative: Optional[float] = None
    trend: Optional[str] = None
    price_change_pct: Optional[float] = None
    confirms_price: Optional[bool] = None
    breakout_confirmed: Optional[bool] = None
    divergence: Optional[str] = None
    interpretation: str = ""
    evidence: List[str] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)
    unavailable: List[str] = field(default_factory=list)


def _band(relative: float):
    for bound, key, label in BANDS:
        if relative >= bound:
            return key, label
    return BANDS[-1][1], BANDS[-1][2]


def analyse_volume(bars: Sequence[Bar], recent_breakout: bool = False) -> VolumeResult:
    result = VolumeResult()
    if len(bars) < 2:
        result.unavailable.append("Volume analysis needs at least two candles.")
        return result

    latest = bars[-1]
    result.current = latest.volume
    result.average20 = average_volume(bars, 20)
    result.average50 = average_volume(bars, 50)
    result.relative = relative_volume(bars, 20)

    if result.relative is None:
        result.unavailable.append(
            "The provider reported no usable volume, so volume analysis is unavailable. "
            "No substitute figure is used."
        )
        return result

    result.relative = round(result.relative, 2)
    result.classification, result.label = _band(result.relative)

    if result.average20 and result.average50:
        result.trend = "rising" if result.average20 > result.average50 else "falling"
        result.evidence.append(
            f"20-candle average volume is {result.trend} against the 50-candle average."
        )

    change = pct_change(latest.close, bars[-2].close)
    result.price_change_pct = round(change, 2) if change is not None else None

    # The central rule: volume confirms a direction, it does not have one.
    if result.price_change_pct is not None:
        rising_volume = result.relative >= 1.3
        if rising_volume and result.price_change_pct > 0:
            result.confirms_price = True
            result.interpretation = (
                f"Volume {result.relative:.2f}x average on a {result.price_change_pct:+.2f}% "
                f"candle: buyers are supporting the move up."
            )
            result.evidence.append(result.interpretation)
        elif rising_volume and result.price_change_pct < 0:
            result.confirms_price = True
            result.interpretation = (
                f"Volume {result.relative:.2f}x average on a {result.price_change_pct:+.2f}% "
                f"candle: the selling is being participated in. Expansion here is not bullish."
            )
            result.conflicts.append(result.interpretation)
        elif not rising_volume and abs(result.price_change_pct) > 2:
            result.confirms_price = False
            result.interpretation = (
                f"A {result.price_change_pct:+.2f}% move on only {result.relative:.2f}x average "
                f"volume: the move is not well participated in."
            )
            result.conflicts.append(result.interpretation)
        else:
            result.interpretation = (
                f"Volume {result.relative:.2f}x average with price {result.price_change_pct:+.2f}%: "
                f"nothing unusual."
            )

    if recent_breakout:
        result.breakout_confirmed = result.relative >= 1.5
        (result.evidence if result.breakout_confirmed else result.conflicts).append(
            f"Breakout volume {result.relative:.2f}x average: "
            + ("confirms the break." if result.breakout_confirmed
               else "below the 1.5x a convincing break usually carries.")
        )

    # Price advancing on steadily shrinking volume is the classic divergence.
    if len(bars) >= 20:
        first = average_volume(bars[-20:-10], 10)
        second = average_volume(bars[-10:], 10)
        price_change = pct_change(bars[-1].close, bars[-10].close)
        if first and second and price_change is not None:
            if price_change > 2 and second < first * 0.8:
                result.divergence = "bearish"
                result.conflicts.append(
                    "Price rose over the last 10 candles while average volume fell by more "
                    "than a fifth: the advance is thinning out."
                )
            elif price_change < -2 and second < first * 0.8:
                result.divergence = "bullish"
                result.evidence.append(
                    "Price fell on shrinking volume: selling pressure is easing."
                )
    return result
