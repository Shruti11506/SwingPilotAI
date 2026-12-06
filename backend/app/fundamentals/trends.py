"""Multi-period financial trend detection (Phase 5, step 2).

The brief's instruction is the design: use multiple periods rather than reading
one isolated number. So every finding here is built from a series, states how
many periods it used, and carries the values it used as evidence.

Two deliberate restraints:

  * A trend is not claimed from two data points. With fewer than three usable
    periods the finding is reported as "insufficient history" - which is a
    result, not a gap to paper over.
  * Direction and consistency are separate facts. Revenue that rose, fell and
    rose again is not an "increasing revenue trend"; it is volatile, and it is
    labelled that way.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from app.data.fundamentals_base import StatementSet
from app.fundamentals.metrics import growth_pct, metric_table, period_metrics, series_for

#: A move smaller than this is noise, not a trend, for percentage-point series.
FLAT_BAND_PP = 0.5
#: And this for percentage-change series.
FLAT_BAND_PCT = 2.0
#: Quarter-on-quarter swing that counts as a "major variation" (step 2).
MAJOR_VARIATION_PCT = 25.0
#: Operating cash flow below this multiple of net profit is weak conversion.
WEAK_CASH_CONVERSION = 0.6

Direction = str  # "improving" | "deteriorating" | "flat" | "volatile" | "unknown"


@dataclass
class TrendFinding:
    key: str
    label: str
    direction: Direction = "unknown"
    #: "strong" | "moderate" | "weak" | None - how consistent the series is.
    strength: Optional[str] = None
    periods_used: int = 0
    #: [(period label, value)] oldest first, exactly what was measured.
    evidence: List[Tuple[str, Optional[float]]] = field(default_factory=list)
    explanation: str = ""
    #: "high" | "medium" | "low" - driven by how much history existed.
    confidence: str = "low"
    unit: str = ""

    @property
    def available(self) -> bool:
        return self.direction != "unknown"


def _clean(series: Sequence[Tuple[str, Optional[float]]]) -> List[Tuple[str, float]]:
    return [(label, value) for label, value in series if value is not None]


def _confidence(count: int) -> str:
    if count >= 5:
        return "high"
    if count >= 4:
        return "medium"
    return "low"


def _consistency(values: Sequence[float]) -> Tuple[str, str]:
    """(direction, strength) from step-by-step moves, oldest first."""
    steps = [b - a for a, b in zip(values, values[1:])]
    if not steps:
        return "unknown", "weak"
    ups = sum(1 for s in steps if s > 0)
    downs = sum(1 for s in steps if s < 0)
    total = len(steps)
    if ups == total:
        return "improving", "strong"
    if downs == total:
        return "deteriorating", "strong"
    if ups >= downs and ups / total >= 0.67:
        return "improving", "moderate"
    if downs > ups and downs / total >= 0.67:
        return "deteriorating", "moderate"
    return "volatile", "weak"


def _direction_from_series(
    key: str,
    label: str,
    series: Sequence[Tuple[str, Optional[float]]],
    unit: str,
    flat_band: float,
    higher_is_better: bool = True,
    percent_change_basis: bool = False,
) -> TrendFinding:
    """Shared trend logic: net move decides direction, step pattern decides strength."""
    usable = _clean(series)
    finding = TrendFinding(key=key, label=label, evidence=list(series), unit=unit)
    if len(usable) < 3:
        finding.periods_used = len(usable)
        finding.explanation = (
            f"{len(usable)} usable period(s) for {label.lower()}. A trend is not claimed "
            f"from fewer than three, so this is reported as insufficient history rather "
            f"than as a direction."
        )
        finding.confidence = "low"
        return finding

    values = [v for _, v in usable]
    finding.periods_used = len(values)
    finding.confidence = _confidence(len(values))
    direction, strength = _consistency(values)

    first, last = values[0], values[-1]
    if percent_change_basis:
        net, net_reason, _ = growth_pct(last, first)
        net_text = (
            f"{net:+.1f}% across {usable[0][0]} to {usable[-1][0]}"
            if net is not None
            else f"net change not expressible as a percentage ({net_reason})"
        )
        flat = net is not None and abs(net) < flat_band
    else:
        net = last - first
        net_text = f"{net:+.2f}{unit} across {usable[0][0]} to {usable[-1][0]}"
        flat = abs(net) < flat_band

    if flat:
        direction, strength = "flat", "moderate"
    elif direction != "volatile":
        rising = (net is not None and net > 0) if percent_change_basis else (net > 0)
        improving = rising if higher_is_better else not rising
        direction = "improving" if improving else "deteriorating"
    else:
        # Volatile stays volatile, but the net move is still worth stating.
        pass

    finding.direction = direction
    finding.strength = strength
    finding.explanation = (
        f"{label}: {net_text}, measured over {len(values)} {('period' if len(values) == 1 else 'periods')}. "
        + {
            "improving": "Each step mostly moved the right way."
            if strength != "strong"
            else "Every step moved the right way.",
            "deteriorating": "Each step mostly moved the wrong way."
            if strength != "strong"
            else "Every step moved the wrong way.",
            "flat": "The net move is inside the noise band, so this is flat rather than trending.",
            "volatile": "The steps alternate in direction, so this is volatile rather than trending.",
        }.get(direction, "")
    )
    return finding


# --------------------------------------------------------------------------- #
# The findings
# --------------------------------------------------------------------------- #
def analyse_trends(statements: Optional[StatementSet]) -> List[TrendFinding]:
    """Every trend the brief asks for, in one pass over the statement set."""
    if statements is None or not statements.ok:
        return [
            TrendFinding(
                key="no_statements", label="Financial trends",
                explanation="No financial statements were retrieved, so no trend can be measured.",
            )
        ]

    findings: List[TrendFinding] = []

    # Growth lines, judged on percentage change.
    for field_name, label, higher_better in (
        ("revenue", "Revenue", True),
        ("net_income", "Net profit", True),
        ("operating_income", "Operating profit", True),
        ("operating_cash_flow", "Operating cash flow", True),
    ):
        findings.append(
            _direction_from_series(
                key=f"{field_name}_trend", label=label,
                series=series_for(statements, field_name), unit="",
                flat_band=FLAT_BAND_PCT, higher_is_better=higher_better,
                percent_change_basis=True,
            )
        )

    # Ratio lines, judged on percentage-point change.
    ratios = metric_table(
        statements, ("operating_margin", "net_margin", "roe", "roce", "debt_to_equity")
    )
    for key, label, unit, higher_better in (
        ("operating_margin", "Operating margin", "pp", True),
        ("net_margin", "Net margin", "pp", True),
        ("roe", "Return on equity", "pp", True),
        ("roce", "Return on capital employed", "pp", True),
        ("debt_to_equity", "Debt to equity", "x", False),
    ):
        findings.append(
            _direction_from_series(
                key=f"{key}_trend", label=label, series=ratios.get(key, []),
                unit=unit, flat_band=FLAT_BAND_PP if unit == "pp" else 0.1,
                higher_is_better=higher_better,
            )
        )

    findings.append(_debt_trend(statements))
    findings.append(_earnings_consistency(statements))
    findings.append(_cash_conversion(statements))
    findings.append(_profit_without_cash(statements))
    findings.extend(_major_variations(statements))
    return findings


def _debt_trend(statements: StatementSet) -> TrendFinding:
    """Absolute debt, which matters even when D/E is flat because equity grew."""
    finding = _direction_from_series(
        key="total_debt_trend", label="Total debt",
        series=series_for(statements, "total_debt"), unit="",
        flat_band=FLAT_BAND_PCT, higher_is_better=False, percent_change_basis=True,
    )
    if finding.direction == "deteriorating":
        finding.explanation += " Rising absolute debt is flagged even when debt-to-equity is stable, because a larger balance still has to be serviced."
    return finding


def _earnings_consistency(statements: StatementSet) -> TrendFinding:
    """How often profit was positive, and how much it swung - not its direction."""
    series = _clean(series_for(statements, "net_income"))
    finding = TrendFinding(
        key="earnings_consistency", label="Earnings consistency",
        evidence=list(series_for(statements, "net_income")),
    )
    if len(series) < 3:
        finding.periods_used = len(series)
        finding.explanation = (
            f"{len(series)} usable profit period(s); consistency needs at least three."
        )
        return finding

    values = [v for _, v in series]
    finding.periods_used = len(values)
    finding.confidence = _confidence(len(values))
    losses = [label for label, value in series if value is not None and value < 0]
    swings: List[float] = []
    for (_, old), (_, new) in zip(series, series[1:]):
        change, _reason, _direction = growth_pct(new, old)
        if change is not None:
            swings.append(abs(change))
    avg_swing = sum(swings) / len(swings) if swings else None

    if losses:
        finding.direction = "deteriorating"
        finding.strength = "strong" if len(losses) > 1 else "moderate"
        finding.explanation = (
            f"Loss-making in {len(losses)} of {len(values)} periods ({', '.join(losses)}). "
            f"Earnings are not consistent."
        )
    else:
        # A big swing is only inconsistency when the DIRECTION also changes.
        # Scoring profit that rose every single year as "volatile" because each
        # rise was large reads as a defect to anyone looking at the number, and
        # quality.py maps volatile to 35/100 - so a compounding company would be
        # marked down for compounding. Direction first, swing size second.
        steps = [b - a for a, b in zip(values, values[1:])]
        all_up = bool(steps) and all(step > 0 for step in steps)
        all_down = bool(steps) and all(step < 0 for step in steps)
        lumpy = avg_swing is not None and avg_swing > MAJOR_VARIATION_PCT
        swing_note = f" The average period-to-period swing is {avg_swing:.0f}%." if lumpy else ""

        if all_up or all_down:
            finding.direction = "improving" if all_up else "deteriorating"
            finding.strength = "moderate" if lumpy else "strong"
            finding.explanation = (
                f"Profit was positive in all {len(values)} periods and moved in one "
                f"direction every period ({'up' if all_up else 'down'})."
                + swing_note
            )
        elif lumpy:
            finding.direction = "volatile"
            finding.strength = "weak"
            finding.explanation = (
                f"Profit was positive in all {len(values)} periods but changed direction "
                f"between them, with an average swing of {avg_swing:.0f}%, so earnings are "
                f"lumpy rather than steady."
            )
        else:
            finding.direction = "improving" if (values[-1] >= values[0]) else "flat"
            finding.strength = "moderate"
            finding.explanation = (
                f"Profit was positive in all {len(values)} periods"
                + (f" with an average swing of {avg_swing:.0f}%." if avg_swing is not None else ".")
            )
    return finding


def _cash_conversion(statements: StatementSet) -> TrendFinding:
    """Operating cash flow against reported profit, period by period."""
    ratios = metric_table(statements, ("cash_conversion",))
    series = ratios.get("cash_conversion", [])
    usable = _clean(series)
    finding = TrendFinding(
        key="cash_conversion", label="Cash conversion", evidence=list(series), unit="x"
    )
    if not usable:
        finding.explanation = (
            "Operating cash flow or net profit was not reported, so cash conversion "
            "could not be measured."
        )
        return finding

    values = [v for _, v in usable]
    finding.periods_used = len(values)
    finding.confidence = _confidence(len(values))
    weak = [label for label, value in usable if value is not None and value < WEAK_CASH_CONVERSION]
    average = sum(values) / len(values)
    latest_label, latest_value = usable[-1]

    if weak:
        finding.direction = "deteriorating"
        # The newest period being weak is the live problem; older weakness is history.
        latest_is_weak = latest_value < WEAK_CASH_CONVERSION
        finding.strength = "strong" if latest_is_weak else "moderate"
        finding.explanation = (
            f"Latest period {latest_label} converted {latest_value:.2f}x. Operating cash flow "
            f"covered less than {WEAK_CASH_CONVERSION:.0%} of reported profit in {len(weak)} of "
            f"{len(values)} periods ({', '.join(weak)}). The {average:.2f}x average across all "
            f"periods is flattered by the stronger earlier years, so it is reported second."
            + (
                " Reported profit is not currently converting into cash."
                if latest_is_weak
                else " The latest period is above the threshold, so this is past rather than current."
            )
        )
    else:
        finding.direction = "improving" if average >= 1 else "flat"
        finding.strength = "moderate"
        finding.explanation = (
            f"Operating cash flow averaged {average:.2f}x reported profit across "
            f"{len(values)} periods."
        )
    return finding


def _profit_without_cash(statements: StatementSet) -> TrendFinding:
    """The specific divergence the brief names: profit up, cash flow not."""
    finding = TrendFinding(
        key="profit_vs_cash_divergence", label="Profit growth vs cash-flow growth", unit="%"
    )
    profit = _clean(series_for(statements, "net_income"))
    cash = _clean(series_for(statements, "operating_cash_flow"))
    if len(profit) < 2 or len(cash) < 2:
        finding.explanation = (
            "Needs two periods of both net profit and operating cash flow; the provider "
            "did not return enough of both."
        )
        return finding

    profit_change, profit_reason, profit_direction = growth_pct(profit[-1][1], profit[0][1])
    cash_change, cash_reason, cash_direction = growth_pct(cash[-1][1], cash[0][1])
    finding.periods_used = min(len(profit), len(cash))
    finding.confidence = _confidence(finding.periods_used)
    finding.evidence = [
        (f"net profit {profit[0][0]}", profit[0][1]),
        (f"net profit {profit[-1][0]}", profit[-1][1]),
        (f"operating cash flow {cash[0][0]}", cash[0][1]),
        (f"operating cash flow {cash[-1][0]}", cash[-1][1]),
    ]

    if profit_change is None or cash_change is None:
        finding.explanation = (
            "Divergence not measurable as a percentage: "
            f"profit - {profit_reason or 'ok'}; cash flow - {cash_reason or 'ok'}. "
            f"Directions were profit {profit_direction or 'unknown'}, cash flow "
            f"{cash_direction or 'unknown'}."
        )
        if profit_direction == "up" and cash_direction in ("down", "worsened_loss"):
            finding.direction = "deteriorating"
            finding.strength = "moderate"
            finding.explanation += " Profit rose while operating cash flow fell."
        return finding

    gap = profit_change - cash_change
    if profit_change > 0 and gap > 20.0:
        finding.direction = "deteriorating"
        finding.strength = "strong" if gap > 50 else "moderate"
        finding.explanation = (
            f"Net profit grew {profit_change:+.1f}% while operating cash flow grew "
            f"{cash_change:+.1f}% - a {gap:.0f} point gap. Profit growth is not supported "
            f"by cash generation, which can indicate receivable build-up, inventory "
            f"build-up or non-cash gains."
        )
    else:
        finding.direction = "flat" if abs(gap) <= 20 else "improving"
        finding.strength = "moderate"
        finding.explanation = (
            f"Net profit grew {profit_change:+.1f}% and operating cash flow "
            f"{cash_change:+.1f}%; cash generation is tracking profit."
        )
    return finding


def _major_variations(statements: StatementSet) -> List[TrendFinding]:
    """Individual periods that moved abnormally - named, not averaged away."""
    out: List[TrendFinding] = []
    for field_name, label in (("revenue", "Revenue"), ("net_income", "Net profit")):
        series = _clean(series_for(statements, field_name))
        if len(series) < 3:
            continue
        spikes: List[Tuple[str, Optional[float]]] = []
        for (old_label, old), (new_label, new) in zip(series, series[1:]):
            change, _reason, _direction = growth_pct(new, old)
            if change is not None and abs(change) >= MAJOR_VARIATION_PCT:
                spikes.append((f"{new_label} vs {old_label}", round(change, 1)))
        if not spikes:
            continue
        out.append(
            TrendFinding(
                key=f"{field_name}_major_variation",
                label=f"Major {label.lower()} variations",
                direction="volatile", strength="moderate",
                periods_used=len(series), confidence=_confidence(len(series)),
                evidence=spikes, unit="%",
                explanation=(
                    f"{len(spikes)} period-to-period move(s) of {MAJOR_VARIATION_PCT:.0f}% or "
                    f"more in {label.lower()}: "
                    f"{', '.join(f'{p} {v:+.1f}%' for p, v in spikes)}. "
                    f"For a {statements.kind} series this can be seasonality, a one-off item "
                    f"or a change in the business - it is flagged, not interpreted."
                ),
            )
        )
    return out


def trend_summary(findings: Sequence[TrendFinding]) -> Dict[str, int]:
    """Counts the UI uses for its headline, without re-deriving anything."""
    out = {"improving": 0, "deteriorating": 0, "flat": 0, "volatile": 0, "unknown": 0}
    for finding in findings:
        out[finding.direction if finding.direction in out else "unknown"] += 1
    return out
