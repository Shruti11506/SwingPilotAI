"""Multi-stock comparison (section 15).

The summary is assembled from computed values. No narrative is invented.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.technical.report import TechnicalReport


@dataclass
class ComparisonRow:
    symbol: str
    name: str
    status: str
    price: Optional[float] = None
    change_pct: Optional[float] = None
    trend: Optional[str] = None
    trend_score: Optional[float] = None
    momentum: Optional[str] = None
    structure: Optional[str] = None
    volume: Optional[str] = None
    volatility: Optional[str] = None
    relative_strength_1m: Optional[float] = None
    setup: Optional[str] = None
    score: Optional[float] = None
    candles: int = 0
    data_quality: Optional[str] = None


@dataclass
class Comparison:
    rows: List[ComparisonRow] = field(default_factory=list)
    ranked_by_score: List[str] = field(default_factory=list)
    summary: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    disclaimer: str = (
        "A comparison of calculated technical readings, not a recommendation. "
        "The score is not a probability of profit."
    )


def compare_reports(reports: List[TechnicalReport]) -> Comparison:
    comparison = Comparison()

    for report in reports:
        comparison.rows.append(
            ComparisonRow(
                symbol=report.symbol,
                name=report.name,
                status=report.status,
                price=report.price,
                change_pct=report.change_pct,
                trend=report.trend.label if report.trend else None,
                trend_score=report.trend.score if report.trend else None,
                momentum=report.momentum.label if report.momentum else None,
                structure=report.structure.label if report.structure else None,
                volume=report.volume.label if report.volume else None,
                volatility=report.volatility.label if report.volatility else None,
                relative_strength_1m=report.relative_strength_1m,
                setup=report.setups.conclusion if report.setups else None,
                score=report.score.total if report.score else None,
                candles=report.candles_analysed,
                data_quality=report.data_quality.status if report.data_quality else None,
            )
        )

    scored = [r for r in comparison.rows if r.score is not None]
    scored.sort(key=lambda r: r.score, reverse=True)
    comparison.ranked_by_score = [r.symbol for r in scored]

    if not scored:
        comparison.summary.append("No stock could be scored, so no comparison is possible.")
        return comparison

    best, worst = scored[0], scored[-1]
    comparison.summary.append(
        f"{best.symbol} scores highest at {best.score:.0f}/100 ({best.trend}, "
        f"momentum {best.momentum}), against {worst.symbol} at {worst.score:.0f}."
    )

    with_setups = [r for r in scored if r.setup and r.setup != "NO VALID SETUP"]
    if with_setups:
        comparison.summary.append(
            "Setups present: "
            + "; ".join(f"{r.symbol} — {r.setup}" for r in with_setups[:4])
            + "."
        )
    else:
        comparison.summary.append("None of these stocks currently shows a valid setup.")

    rs = [r for r in scored if r.relative_strength_1m is not None]
    if rs:
        strongest = max(rs, key=lambda r: r.relative_strength_1m)
        comparison.summary.append(
            f"{strongest.symbol} leads on relative strength at "
            f"{strongest.relative_strength_1m:+.2f}% versus the index over a month."
        )

    degraded = [r for r in comparison.rows if r.data_quality and r.data_quality != "ok"]
    if degraded:
        comparison.notes.append(
            "Data quality is not clean for: "
            + ", ".join(f"{r.symbol} ({r.data_quality}, {r.candles} candles)" for r in degraded)
            + ". Their scores carry a reduction and should be weighed accordingly."
        )
    missing = [r for r in comparison.rows if r.score is None]
    if missing:
        comparison.notes.append(
            "Could not be analysed: " + ", ".join(r.symbol for r in missing) + "."
        )
    return comparison
