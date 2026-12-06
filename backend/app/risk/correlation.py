"""Correlation and similar-trade risk (section 6).

Two different symbols are not two independent risks. Where reliable return
history is available this module computes a real Pearson correlation; where it
is NOT, it says so plainly rather than assuming diversification, and falls back
to a transparent proxy: positions sharing a sector (and, by extension, the same
broad market drivers) are flagged as a correlated GROUP even without price
history.

The honesty rule the brief insists on is kept throughout: insufficient data is
disclosed as a limitation, never papered over with a fabricated number.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from app.risk.inputs import PortfolioState, Position
from app.risk.profile import RiskProfile

#: Correlation at or above this is treated as "highly correlated".
HIGH_CORRELATION = 0.7
#: Minimum overlapping return observations for a correlation to be trusted.
MIN_OBSERVATIONS = 30


@dataclass
class CorrelationPair:
    symbol_a: str
    symbol_b: str
    correlation: Optional[float]
    observations: int
    basis: str                       # "returns" | "sector_proxy" | "unavailable"
    high: bool = False
    note: str = ""


@dataclass
class CorrelatedGroup:
    key: str
    members: List[str]
    basis: str
    combined_exposure: float
    exposure_pct: float
    over_limit: bool = False
    note: str = ""


@dataclass
class CorrelationRisk:
    pairs: List[CorrelationPair] = field(default_factory=list)
    groups: List[CorrelatedGroup] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    data_available: bool = True


def pearson(a: Sequence[float], b: Sequence[float]) -> Optional[float]:
    """Pearson correlation, or None when it cannot be trusted. Pure arithmetic."""
    n = min(len(a), len(b))
    if n < MIN_OBSERVATIONS:
        return None
    a, b = a[:n], b[:n]
    mean_a = sum(a) / n
    mean_b = sum(b) / n
    cov = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b))
    var_a = sum((x - mean_a) ** 2 for x in a)
    var_b = sum((y - mean_b) ** 2 for y in b)
    if var_a <= 0 or var_b <= 0:
        return None
    return round(cov / (var_a ** 0.5 * var_b ** 0.5), 3)


def calculate_correlation_risk(
    portfolio: PortfolioState,
    profile: RiskProfile,
    returns: Optional[Dict[str, Sequence[float]]] = None,
    candidate: Optional[Position] = None,
) -> CorrelationRisk:
    """Pairwise correlation where data allows, sector grouping where it does not."""
    out = CorrelationRisk()
    positions = list(portfolio.open_positions)
    if candidate is not None:
        positions = positions + [candidate]
    returns = returns or {}
    total_capital = profile.total_capital

    symbols = [p.symbol for p in positions]
    if len(symbols) < 2:
        out.limitations.append("Fewer than two positions, so there is no correlation to assess.")
        return out

    # --- pairwise correlation from real returns where available ------------
    measured_any = False
    for i in range(len(positions)):
        for j in range(i + 1, len(positions)):
            a, b = positions[i], positions[j]
            series_a = returns.get(a.symbol)
            series_b = returns.get(b.symbol)
            if series_a is not None and series_b is not None:
                corr = pearson(series_a, series_b)
                if corr is not None:
                    measured_any = True
                    pair = CorrelationPair(
                        a.symbol, b.symbol, corr, min(len(series_a), len(series_b)),
                        "returns", high=abs(corr) >= HIGH_CORRELATION,
                    )
                    if pair.high:
                        pair.note = (
                            f"{a.symbol} and {b.symbol} move together "
                            f"({corr:+.2f}); holding both is closer to one larger position."
                        )
                        out.warnings.append(pair.note)
                    out.pairs.append(pair)
                    continue
                out.pairs.append(CorrelationPair(
                    a.symbol, b.symbol, None, min(len(series_a), len(series_b)),
                    "unavailable",
                    note=f"Only {min(len(series_a), len(series_b))} overlapping observations; "
                         f"at least {MIN_OBSERVATIONS} are needed.",
                ))

    if not measured_any:
        out.limitations.append(
            "No reliable return history was supplied for these symbols, so true correlation "
            "could not be computed. Sector grouping below is a transparent proxy, not a "
            "measured correlation."
        )
        out.data_available = False

    # --- sector-proxy groups (always computed; the honest fallback) --------
    by_sector: Dict[str, List[Position]] = {}
    for position in positions:
        by_sector.setdefault(position.sector or "unclassified", []).append(position)
    limit_amount = total_capital * profile.max_correlated_group_exposure_pct / 100.0
    for sector, members in by_sector.items():
        if sector == "unclassified" or len(members) < 2:
            continue
        combined = round(sum(p.capital_deployed for p in members), 2)
        exposure_pct = round(combined / total_capital * 100.0, 3) if total_capital else 0.0
        group = CorrelatedGroup(
            key=sector, members=[p.symbol for p in members], basis="sector_proxy",
            combined_exposure=combined, exposure_pct=exposure_pct,
            over_limit=combined > limit_amount,
            note=(
                f"{len(members)} positions in {sector} share sector drivers and move together "
                f"more than unrelated stocks."
            ),
        )
        out.groups.append(group)
        if group.over_limit:
            out.warnings.append(
                f"Correlated-group exposure: {sector} holds {exposure_pct:.1f}% of capital "
                f"across {len(members)} positions, above the "
                f"{profile.max_correlated_group_exposure_pct:.0f}% correlated-group limit."
            )
    return out
