"""Momentum analysis (section 7).

Overbought is not bearish and oversold is not bullish: a strong trend can hold
RSI above 70 for weeks. Every RSI reading here is interpreted against the trend.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from app.analysis.indicators import crossover, macd, roc, rsi, rsi_series
from app.data.base import Bar

BANDS = [
    (0.55, "strong_positive", "Strong positive"),
    (0.20, "positive", "Positive"),
    (-0.20, "neutral", "Neutral"),
    (-0.55, "weakening", "Weakening"),
    (-1.01, "negative", "Negative"),
]


@dataclass
class MomentumResult:
    classification: str = "neutral"
    label: str = "Neutral"
    score: Optional[float] = None
    rsi14: Optional[float] = None
    rsi_zone: Optional[str] = None
    rsi_interpretation: str = ""
    macd_line: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    macd_cross: Optional[str] = None
    histogram_trend: Optional[str] = None
    roc10: Optional[float] = None
    roc20: Optional[float] = None
    acceleration: Optional[str] = None
    consistency_pct: Optional[float] = None
    divergence: Optional[str] = None
    evidence: List[str] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)
    unavailable: List[str] = field(default_factory=list)


def _band(score: float):
    for bound, key, label in BANDS:
        if score >= bound:
            return key, label
    return BANDS[-1][1], BANDS[-1][2]


def analyse_momentum(bars: Sequence[Bar], trend_classification: Optional[str] = None) -> MomentumResult:
    result = MomentumResult()
    if len(bars) < 20:
        result.unavailable.append(f"Momentum needs about 20 candles; {len(bars)} available.")
        return result

    closes = [b.close for b in bars]
    parts: List[float] = []

    # --- RSI, read against the trend ---------------------------------------
    result.rsi14 = rsi(closes, 14)
    if result.rsi14 is None:
        result.unavailable.append("RSI14: fewer than 15 candles.")
    else:
        result.rsi14 = round(result.rsi14, 2)
        bullish_trend = trend_classification in ("bullish", "strong_bullish")
        bearish_trend = trend_classification in ("bearish", "strong_bearish")

        if result.rsi14 >= 70:
            result.rsi_zone = "overbought"
            result.rsi_interpretation = (
                "RSI above 70. In a strong uptrend this signals strength and can persist "
                "for weeks; it is not a sell signal on its own."
                if bullish_trend else
                "RSI above 70 without a confirmed uptrend behind it: the move may be stretched."
            )
        elif result.rsi14 <= 30:
            result.rsi_zone = "oversold"
            result.rsi_interpretation = (
                "RSI below 30 inside a downtrend. Oversold does not mean cheap; downtrends "
                "routinely stay oversold."
                if bearish_trend else
                "RSI below 30 without a confirmed downtrend: possible exhaustion, but it "
                "needs confirmation before it means anything."
            )
        else:
            result.rsi_zone = "neutral"
            result.rsi_interpretation = f"RSI {result.rsi14:.1f} sits in the neutral band."
        result.evidence.append(result.rsi_interpretation)
        parts.append(max(-1.0, min(1.0, (result.rsi14 - 50.0) / 25.0)))

    # --- MACD ---------------------------------------------------------------
    values = macd(closes)
    if values is None:
        result.unavailable.append("MACD: fewer than 35 candles.")
    else:
        result.macd_line = round(values["line"], 4) if values["line"] is not None else None
        result.macd_signal = round(values["signal"], 4) if values["signal"] is not None else None
        result.macd_histogram = round(values["histogram"], 4) if values["histogram"] is not None else None
        result.macd_cross = crossover(values["line_series"], values["signal_series"])

        hist = [h for h in values["histogram_series"] if h is not None]
        if len(hist) >= 4:
            recent = hist[-3:]
            expanding = abs(recent[-1]) > abs(recent[0])
            result.histogram_trend = "expanding" if expanding else "contracting"
            direction = "strengthening" if expanding else "weakening"
            sign = "bullish" if recent[-1] > 0 else "bearish"
            result.evidence.append(
                f"MACD histogram is {result.histogram_trend}: {sign} momentum is {direction}."
            )
        if result.macd_cross:
            (result.evidence if result.macd_cross == "bullish" else result.conflicts).append(
                f"MACD {result.macd_cross} crossover on the latest candle."
            )
        if result.macd_histogram is not None:
            parts.append(1.0 if result.macd_histogram > 0 else -1.0)

    # --- rate of change -----------------------------------------------------
    result.roc10 = roc(closes, 10)
    result.roc20 = roc(closes, 20)
    if result.roc10 is not None:
        result.roc10 = round(result.roc10, 2)
        parts.append(max(-1.0, min(1.0, result.roc10 / 8.0)))
    if result.roc10 is not None and result.roc20 is not None:
        result.roc20 = round(result.roc20, 2)
        half = result.roc20 / 2.0
        result.acceleration = "accelerating" if result.roc10 > half else "decelerating"
        (result.evidence if result.acceleration == "accelerating" else result.conflicts).append(
            f"10-candle change {result.roc10:+.2f}% against {result.roc20:+.2f}% over 20: "
            f"momentum is {result.acceleration}."
        )

    # --- consistency --------------------------------------------------------
    window = closes[-20:]
    ups = sum(1 for a, b in zip(window, window[1:]) if b > a)
    result.consistency_pct = round(100.0 * ups / max(1, len(window) - 1), 1)

    # --- divergence (only where it is legible) ------------------------------
    series = rsi_series(closes, 14)
    usable = [(i, v) for i, v in enumerate(series) if v is not None]
    if len(usable) >= 40:
        mid = len(usable) // 2
        first_half, second_half = usable[:mid], usable[mid:]
        price_first = max(closes[i] for i, _ in first_half)
        price_second = max(closes[i] for i, _ in second_half)
        rsi_first = max(v for _, v in first_half)
        rsi_second = max(v for _, v in second_half)
        if price_second > price_first and rsi_second < rsi_first - 3:
            result.divergence = "bearish"
            result.conflicts.append(
                "Price made a higher high while RSI made a lower high: bearish divergence. "
                "Divergence is a caution flag, not a reversal signal."
            )
        elif price_second < price_first and rsi_second > rsi_first + 3:
            result.divergence = "bullish"
            result.evidence.append(
                "Price made a lower high while RSI made a higher high: bullish divergence."
            )
    else:
        result.unavailable.append("Divergence needs about 55 candles to be legible.")

    if not parts:
        result.unavailable.append("No momentum input could be calculated.")
        return result

    score = sum(parts) / len(parts)
    result.score = round(score, 4)
    result.classification, result.label = _band(score)

    if result.classification in ("strong_positive", "positive") and result.divergence == "bearish":
        result.conflicts.append(
            "Momentum reads positive but diverges from price; treat continuation as less certain."
        )
    return result
