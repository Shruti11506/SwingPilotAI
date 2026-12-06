"""Side-by-side fundamental comparison (Phase 5, step 9).

Comparison is per metric, not a single verdict. Ranking several companies on one
blended number hides the trade-off that matters - the cheaper company is often
the one with the weaker balance sheet - so each row ranks independently and the
row says which direction counts as better.

A company missing a metric is ranked ``None`` for that row. It is never placed
last by treating absent data as zero.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from app.fundamentals.metrics import MetricValue
from app.fundamentals.quality import QualityAssessment
from app.fundamentals.valuation import ValuationAssessment

#: metric key -> (label, unit, higher_is_better)
COMPARISON_ROWS = (
    ("quality_score", "Quality score", "/100", True),
    ("revenue_growth", "Revenue growth", "%", True),
    ("net_income_growth", "Net profit growth", "%", True),
    ("operating_margin", "Operating margin", "%", True),
    ("net_margin", "Net margin", "%", True),
    ("roe", "Return on equity", "%", True),
    ("roce", "Return on capital employed", "%", True),
    ("debt_to_equity", "Debt to equity", "x", False),
    ("interest_coverage", "Interest coverage", "x", True),
    ("cash_conversion", "Cash conversion", "x", True),
    ("pe", "P/E", "x", False),
    ("pb", "P/B", "x", False),
    ("ev_ebitda", "EV/EBITDA", "x", False),
)


@dataclass
class ComparisonCell:
    symbol: str
    value: Optional[float] = None
    rank: Optional[int] = None
    reason: Optional[str] = None

    @property
    def available(self) -> bool:
        return self.value is not None


@dataclass
class ComparisonRow:
    key: str
    label: str
    unit: str
    higher_is_better: bool
    cells: List[ComparisonCell] = field(default_factory=list)
    #: Symbols that could not be ranked, and why.
    unranked: Dict[str, str] = field(default_factory=dict)

    @property
    def best(self) -> Optional[str]:
        ranked = [c for c in self.cells if c.rank == 1]
        return ranked[0].symbol if len(ranked) == 1 else None


@dataclass
class FundamentalSubject:
    """One company's already-computed figures. This module does no fetching."""

    symbol: str
    name: Optional[str] = None
    quality: Optional[QualityAssessment] = None
    valuation: Optional[ValuationAssessment] = None
    metrics: Dict[str, MetricValue] = field(default_factory=dict)
    growth: Dict[str, MetricValue] = field(default_factory=dict)
    red_flag_counts: Dict[str, int] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class FundamentalComparison:
    symbols: List[str]
    rows: List[ComparisonRow] = field(default_factory=list)
    names: Dict[str, str] = field(default_factory=dict)
    red_flags: Dict[str, Dict[str, int]] = field(default_factory=dict)
    errors: Dict[str, str] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    disclaimer: str = (
        "A metric-by-metric screening comparison of retrieved financials. It does not rank "
        "the companies as investments, and a company leading most rows is not therefore the "
        "better holding."
    )


def _value_for(subject: FundamentalSubject, key: str) -> tuple:
    """(value, reason) for one comparison key, from already-computed objects."""
    if key == "quality_score":
        if subject.quality is None:
            return None, "no quality assessment"
        return subject.quality.score, (
            None if subject.quality.score is not None else "no component could be scored"
        )
    if key in ("pe", "pb", "ev_ebitda"):
        if subject.valuation is None:
            return None, "no valuation assessment"
        multiple = subject.valuation.multiple(key)
        if multiple is None:
            return None, "multiple not evaluated"
        return multiple.value, multiple.reason
    source = subject.growth if key.endswith("_growth") else subject.metrics
    metric = source.get(key)
    if metric is None:
        return None, "not computed"
    return metric.value, metric.reason


def compare_fundamentals(subjects: Sequence[FundamentalSubject]) -> FundamentalComparison:
    out = FundamentalComparison(symbols=[s.symbol for s in subjects])
    for subject in subjects:
        if subject.name:
            out.names[subject.symbol] = subject.name
        if subject.error:
            out.errors[subject.symbol] = subject.error
        if subject.red_flag_counts:
            out.red_flags[subject.symbol] = subject.red_flag_counts

    usable = [s for s in subjects if not s.error]
    if len(usable) < 2:
        out.notes.append(
            f"{len(usable)} of {len(subjects)} symbol(s) returned data, so there is nothing "
            f"to compare - a comparison needs at least two."
            + (" The failures are listed per symbol." if out.errors else "")
        )
        return out

    for key, label, unit, higher_is_better in COMPARISON_ROWS:
        row = ComparisonRow(key=key, label=label, unit=unit, higher_is_better=higher_is_better)
        for subject in usable:
            value, reason = _value_for(subject, key)
            row.cells.append(ComparisonCell(symbol=subject.symbol, value=value, reason=reason))
            if value is None:
                row.unranked[subject.symbol] = reason or "not available"

        ranked = [c for c in row.cells if c.available]
        if len(ranked) >= 2:
            ranked.sort(key=lambda c: c.value, reverse=higher_is_better)  # type: ignore[arg-type]
            position = 0
            previous: Optional[float] = None
            for index, cell in enumerate(ranked, start=1):
                if previous is None or cell.value != previous:
                    position = index
                    previous = cell.value
                cell.rank = position
        elif len(ranked) == 1:
            row.unranked[ranked[0].symbol] = (
                "only company with this metric, so there is nothing to rank it against"
            )
        out.rows.append(row)

    thin = [r.label for r in out.rows if sum(1 for c in r.cells if c.available) < 2]
    if thin:
        out.notes.append(
            f"{len(thin)} row(s) could not be ranked because fewer than two companies "
            f"reported the figure: {', '.join(thin)}."
        )
    kinds = {
        s.quality.statement_kind
        for s in usable
        if s.quality and s.quality.statement_kind
    }
    if len(kinds) > 1:
        out.notes.append(
            f"Companies are compared on different statement bases ({', '.join(sorted(kinds))}), "
            f"which makes the growth rows not strictly like-for-like."
        )
    return out
