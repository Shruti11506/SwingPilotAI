"""Eligibility and quality filters.

Nothing is dropped silently: every rejected stock carries a machine-readable
code and a human sentence. Filters that cannot be evaluated because the data is
missing reject the stock as "unknown data" rather than letting it through.

Bid/ask spread is deliberately absent: the provider does not expose quote data,
and inventing it would be worse than omitting it.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import List, Optional

from app.scanner.metrics import StockMetrics


@dataclass
class EligibilityConfig:
    """Every threshold is configurable; these defaults suit NSE mid/large caps."""

    min_price: float = 20.0
    max_price: Optional[float] = None
    min_avg_volume: float = 100_000.0
    #: Average daily traded value in rupees. 1 crore = 10,000,000.
    min_avg_traded_value: float = 50_000_000.0
    min_bars: int = 60
    max_atr_pct: Optional[float] = 12.0
    min_atr_pct: Optional[float] = None
    max_staleness_days: int = 7
    exclude_penny_stocks: bool = True
    penny_threshold: float = 20.0

    def describe(self) -> List[str]:
        out = [
            f"Price at least ₹{self.min_price:,.0f}",
            f"Average volume at least {self.min_avg_volume:,.0f} shares",
            f"Average traded value at least ₹{self.min_avg_traded_value:,.0f}",
            f"At least {self.min_bars} daily bars of history",
            f"Data no older than {self.max_staleness_days} days",
        ]
        if self.max_price:
            out.append(f"Price at most ₹{self.max_price:,.0f}")
        if self.max_atr_pct:
            out.append(f"ATR at most {self.max_atr_pct}% of price")
        if self.min_atr_pct:
            out.append(f"ATR at least {self.min_atr_pct}% of price")
        return out


@dataclass
class Rejection:
    code: str
    message: str


@dataclass
class EligibilityResult:
    eligible: bool
    rejections: List[Rejection] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    @property
    def primary_reason(self) -> Optional[str]:
        return self.rejections[0].message if self.rejections else None


def check_eligibility(
    m: StockMetrics,
    config: EligibilityConfig,
    today: Optional[date] = None,
) -> EligibilityResult:
    result = EligibilityResult(eligible=True)
    today = today or datetime.now(timezone.utc).date()

    def reject(code: str, message: str) -> None:
        result.eligible = False
        result.rejections.append(Rejection(code, message))

    # --- data availability -------------------------------------------------
    if not m.has_core_data:
        reject("no_data", "No usable price data was returned for this symbol.")
        return result

    if m.bars_available < config.min_bars:
        reject(
            "insufficient_history",
            f"Only {m.bars_available} daily bars available; {config.min_bars} required "
            f"for the metrics this scan depends on.",
        )

    if m.as_of is not None:
        age = (today - m.as_of).days
        if age > config.max_staleness_days:
            reject(
                "stale_data",
                f"Latest bar is {age} days old (limit {config.max_staleness_days}); "
                f"the symbol may be suspended or delisted.",
            )
    else:
        reject("stale_data", "No bar date was returned, so freshness cannot be checked.")

    # --- price -------------------------------------------------------------
    if m.price is None:
        reject("no_price", "No price available.")
    else:
        if m.price < config.min_price:
            reject(
                "price_below_minimum",
                f"Price ₹{m.price:,.2f} is below the ₹{config.min_price:,.0f} minimum.",
            )
        if config.max_price is not None and m.price > config.max_price:
            reject(
                "price_above_maximum",
                f"Price ₹{m.price:,.2f} is above the ₹{config.max_price:,.0f} maximum.",
            )
        if config.exclude_penny_stocks and m.price < config.penny_threshold:
            reject(
                "penny_stock",
                f"Price ₹{m.price:,.2f} is below the ₹{config.penny_threshold:,.0f} "
                f"penny-stock threshold.",
            )

    # --- liquidity ---------------------------------------------------------
    if m.avg_volume20 is None:
        reject(
            "liquidity_unknown",
            "Average volume could not be calculated; the provider returned no volume data.",
        )
    elif m.avg_volume20 < config.min_avg_volume:
        reject(
            "insufficient_liquidity",
            f"20-day average volume {m.avg_volume20:,.0f} is below the "
            f"{config.min_avg_volume:,.0f} minimum.",
        )

    if m.avg_traded_value20 is None:
        result.warnings.append("Average traded value unavailable.")
    elif m.avg_traded_value20 < config.min_avg_traded_value:
        reject(
            "insufficient_traded_value",
            f"20-day average traded value ₹{m.avg_traded_value20:,.0f} is below the "
            f"₹{config.min_avg_traded_value:,.0f} minimum.",
        )

    # --- volatility --------------------------------------------------------
    if m.atr_pct is None:
        result.warnings.append("ATR unavailable, so volatility limits were not applied.")
    else:
        if config.max_atr_pct is not None and m.atr_pct > config.max_atr_pct:
            reject(
                "excessive_volatility",
                f"ATR is {m.atr_pct:.2f}% of price, above the {config.max_atr_pct}% limit.",
            )
        if config.min_atr_pct is not None and m.atr_pct < config.min_atr_pct:
            reject(
                "insufficient_volatility",
                f"ATR is {m.atr_pct:.2f}% of price, below the {config.min_atr_pct}% minimum "
                f"needed for a swing move to be worth taking.",
            )

    # --- data quality warnings --------------------------------------------
    if m.ema200 is None:
        result.warnings.append("EMA200 unavailable: long-term trend context is missing.")
    if m.relative_strength.get("1m") is None:
        result.warnings.append("Relative strength unavailable: benchmark data missing.")

    return result
