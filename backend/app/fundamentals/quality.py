"""Company quality scoring (Phase 5, step 2).

A transparent framework, built the same way the Phase 4 technical score is:
fixed published weights, components dropped and weights renormalised when the
data is not there, and a coverage multiplier rather than a coverage component -
because awarding points for *having* data lets a thinly reported company
out-score a well documented one.

Weighting rationale, recorded here so it can be argued with:

  Profitability        20  what the business actually earns on sales
  Growth               20  whether that is expanding
  Financial stability  20  leverage and interest cover; an over-levered company
                           is the one whose chart breaks on a single headline,
                           which is why it carries as much weight as growth
  Capital efficiency   15  ROE / ROCE - returns on the money employed
  Cash-flow quality    15  whether reported profit arrives as cash
  Earnings consistency 10  smallest weight on purpose: the provider serves at
                           most 4 annual or 5 quarterly periods, so consistency
                           is measured over too short a window to carry more

THIS IS A QUALITY SCREEN, NOT A RETURN FORECAST. A score of 80 does not mean an
80% chance of profit, or an expected 80% return, or that the stock will rise.
It means the retrieved financials scored 80 on these six axes.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from app.data.fundamentals_base import StatementSet
from app.fundamentals.metrics import MetricValue, growth_metrics, period_metrics
from app.fundamentals.trends import TrendFinding

WEIGHTS: Dict[str, float] = {
    "profitability": 20.0,
    "growth": 20.0,
    "stability": 20.0,
    "capital_efficiency": 15.0,
    "cash_flow_quality": 15.0,
    "earnings_consistency": 10.0,
}

COMPONENT_LABELS: Dict[str, str] = {
    "profitability": "Profitability",
    "growth": "Growth",
    "stability": "Financial stability",
    "capital_efficiency": "Capital efficiency",
    "cash_flow_quality": "Cash-flow quality",
    "earnings_consistency": "Earnings consistency",
}

SCORE_DISCLAIMER = (
    "A screening score computed from retrieved financial statements. It is not a "
    "probability of profit, an expected return, or a recommendation."
)

#: Scores below this coverage are reported but marked as weakly evidenced.
MIN_COVERAGE_FOR_CONFIDENCE = 0.6
#: Debt-to-equity at or above which a rising debt balance counts against stability.
MATERIAL_LEVERAGE = 1.0


def band_score(value: Optional[float], bands: Sequence[Tuple[float, float]], top: float) -> Optional[float]:
    """Map a value onto a 0-100 score. ``bands`` is ascending (upper_bound, score)."""
    if value is None:
        return None
    for upper, score in bands:
        if value < upper:
            return score
    return top


@dataclass
class Signal:
    """One measured input to a component, with the figure that produced it."""

    key: str
    label: str
    score: Optional[float]
    detail: str
    value: Optional[float] = None
    unit: str = ""


@dataclass
class QualityComponent:
    key: str
    label: str
    score: Optional[float]
    weight: float
    signals: List[Signal] = field(default_factory=list)
    detail: str = ""

    @property
    def available(self) -> bool:
        return self.score is not None


@dataclass
class QualityAssessment:
    symbol: str
    score: Optional[float]
    band: str
    components: List[QualityComponent] = field(default_factory=list)
    positives: List[str] = field(default_factory=list)
    negatives: List[str] = field(default_factory=list)
    missing_data: List[str] = field(default_factory=list)
    explanation: str = ""
    #: Share of total weight that had data, before renormalisation.
    coverage: float = 0.0
    confidence: str = "low"
    weights: Dict[str, float] = field(default_factory=lambda: dict(WEIGHTS))
    disclaimer: str = SCORE_DISCLAIMER
    period_label: Optional[str] = None
    statement_kind: Optional[str] = None


def _average(scores: Sequence[Optional[float]]) -> Optional[float]:
    present = [s for s in scores if s is not None]
    return sum(present) / len(present) if present else None


def _signal(key: str, label: str, metric: Optional[MetricValue], bands, top: float, unit: str) -> Signal:
    """Turn a MetricValue into a scored signal, carrying its reason when absent."""
    if metric is None:
        return Signal(key=key, label=label, score=None, detail="not computed", unit=unit)
    if not metric.available:
        return Signal(
            key=key, label=label, score=None,
            detail=metric.reason or "not available", unit=unit,
        )
    score = band_score(metric.value, bands, top)
    return Signal(
        key=key, label=label, score=score, value=metric.value, unit=unit,
        detail=f"{metric.label} {metric.value:.2f}{unit} ({metric.period})",
    )


# Band tables. Each is (upper_bound_exclusive, score), ascending, plus a top score.
_NET_MARGIN_BANDS = ((0, 5.0), (3, 30.0), (6, 45.0), (10, 60.0), (15, 75.0), (22, 88.0))
_OP_MARGIN_BANDS = ((0, 5.0), (5, 30.0), (10, 48.0), (15, 62.0), (22, 78.0), (30, 90.0))
_ROE_BANDS = ((0, 5.0), (8, 25.0), (12, 45.0), (15, 60.0), (20, 75.0), (28, 88.0))
_ROCE_BANDS = ((0, 5.0), (8, 25.0), (12, 45.0), (16, 62.0), (22, 78.0), (30, 90.0))
_GROWTH_BANDS = ((-10, 5.0), (0, 20.0), (5, 40.0), (12, 58.0), (20, 75.0), (35, 88.0))
_DE_BANDS = ((0.25, 95.0), (0.5, 85.0), (1.0, 70.0), (1.5, 50.0), (2.0, 32.0), (3.0, 15.0))
_COVERAGE_BANDS = ((1.5, 10.0), (2.5, 30.0), (4.0, 50.0), (6.0, 68.0), (10.0, 82.0), (20.0, 92.0))
_CASH_CONV_BANDS = ((0.3, 10.0), (0.6, 30.0), (0.8, 50.0), (1.0, 68.0), (1.3, 82.0), (2.0, 90.0))
_FCF_MARGIN_BANDS = ((0, 10.0), (3, 35.0), (6, 52.0), (10, 68.0), (15, 82.0), (22, 90.0))


def assess_quality(
    symbol: str,
    statements: Optional[StatementSet],
    trends: Optional[Sequence[TrendFinding]] = None,
) -> QualityAssessment:
    """Score the six axes from the newest period plus the trend findings."""
    if statements is None or not statements.ok or statements.latest is None:
        return QualityAssessment(
            symbol=symbol, score=None, band="unscored",
            missing_data=["financial statements"],
            explanation=(
                "No financial statements were retrieved, so no quality score is produced. "
                "An unscored company is not a low-quality company."
            ),
        )

    latest = statements.latest
    metrics = period_metrics(latest)
    growth = growth_metrics(statements)
    trend_map = {t.key: t for t in (trends or [])}

    components: List[QualityComponent] = []

    # 1. Profitability -------------------------------------------------------
    profitability = [
        _signal("net_margin", "Net margin", metrics.get("net_margin"), _NET_MARGIN_BANDS, 95.0, "%"),
        _signal("operating_margin", "Operating margin", metrics.get("operating_margin"), _OP_MARGIN_BANDS, 95.0, "%"),
    ]
    components.append(
        QualityComponent(
            key="profitability", label=COMPONENT_LABELS["profitability"],
            score=_average([s.score for s in profitability]),
            weight=WEIGHTS["profitability"], signals=profitability,
            detail="Margins earned on sales in the latest reported period.",
        )
    )

    # 2. Growth --------------------------------------------------------------
    growth_signals = [
        _signal("revenue_growth", "Revenue growth", growth.get("revenue_growth"), _GROWTH_BANDS, 95.0, "%"),
        _signal("net_income_growth", "Net profit growth", growth.get("net_income_growth"), _GROWTH_BANDS, 95.0, "%"),
    ]
    # A loss that deepened scores the floor rather than dropping out: "no
    # percentage" must not become "no penalty".
    for signal, metric_key in (("net_income_growth", "net_income_growth"), ("revenue_growth", "revenue_growth")):
        metric = growth.get(metric_key)
        target = next((s for s in growth_signals if s.key == signal), None)
        if target and target.score is None and metric and metric.direction in ("worsened_loss",):
            target.score = 5.0
            target.detail = "loss deepened versus the base period; scored at the floor rather than skipped"
    components.append(
        QualityComponent(
            key="growth", label=COMPONENT_LABELS["growth"],
            score=_average([s.score for s in growth_signals]),
            weight=WEIGHTS["growth"], signals=growth_signals,
            detail=(
                f"Year-on-year change, {statements.kind} basis. "
                f"{statements.coverage_note or ''}".strip()
            ),
        )
    )

    # 3. Financial stability -------------------------------------------------
    stability = [
        _signal("debt_to_equity", "Debt to equity", metrics.get("debt_to_equity"), _DE_BANDS, 8.0, "x"),
        _signal("interest_coverage", "Interest coverage", metrics.get("interest_coverage"), _COVERAGE_BANDS, 95.0, "x"),
    ]
    debt_trend = trend_map.get("total_debt_trend")
    de_metric = metrics.get("debt_to_equity")
    leverage = de_metric.value if de_metric and de_metric.available else None
    if debt_trend and debt_trend.direction == "deteriorating":
        # Rising absolute debt only indicates instability when the balance sheet
        # is actually levered. Debt growing slower than equity - a company whose
        # debt-to-equity is still low - is funding, not fragility, so it is noted
        # without a penalty rather than scored as a weakness.
        material = leverage is None or leverage >= MATERIAL_LEVERAGE
        stability.append(
            Signal(
                key="debt_rising", label="Debt trajectory",
                score=25.0 if material else 60.0,
                detail=(
                    debt_trend.explanation
                    if material
                    else (
                        f"{debt_trend.explanation} Debt to equity is still "
                        f"{leverage:.2f}x, below {MATERIAL_LEVERAGE}x, so the rise is noted "
                        f"without being scored as instability."
                    )
                ),
            )
        )
    elif debt_trend and debt_trend.direction in ("improving", "flat"):
        stability.append(
            Signal(
                key="debt_rising", label="Debt trajectory", score=75.0,
                detail=debt_trend.explanation,
            )
        )
    equity_metric = metrics.get("debt_to_equity")
    if equity_metric and equity_metric.direction == "negative_equity":
        stability.append(
            Signal(
                key="negative_equity", label="Negative equity", score=0.0,
                detail="Shareholder equity is negative - the balance sheet is impaired.",
            )
        )
    components.append(
        QualityComponent(
            key="stability", label=COMPONENT_LABELS["stability"],
            score=_average([s.score for s in stability]),
            weight=WEIGHTS["stability"], signals=stability,
            detail="Leverage, ability to service it, and the direction of the debt balance.",
        )
    )

    # 4. Capital efficiency --------------------------------------------------
    efficiency = [
        _signal("roe", "Return on equity", metrics.get("roe"), _ROE_BANDS, 95.0, "%"),
        _signal("roce", "Return on capital employed", metrics.get("roce"), _ROCE_BANDS, 95.0, "%"),
    ]
    components.append(
        QualityComponent(
            key="capital_efficiency", label=COMPONENT_LABELS["capital_efficiency"],
            score=_average([s.score for s in efficiency]),
            weight=WEIGHTS["capital_efficiency"], signals=efficiency,
            detail="Returns on shareholder funds and on total capital employed. ROCE is computed by SwingPilot, not reported by the provider.",
        )
    )

    # 5. Cash-flow quality ---------------------------------------------------
    cash = [
        _signal("cash_conversion", "Operating cash flow / net profit", metrics.get("cash_conversion"), _CASH_CONV_BANDS, 92.0, "x"),
        _signal("fcf_margin", "Free cash flow margin", metrics.get("fcf_margin"), _FCF_MARGIN_BANDS, 95.0, "%"),
    ]
    ocf = metrics.get("operating_cash_flow")
    if ocf and ocf.available and ocf.value is not None and ocf.value < 0:
        cash.append(
            Signal(
                key="negative_ocf", label="Negative operating cash flow", score=0.0,
                detail=f"Operating cash flow was negative in {ocf.period}.",
            )
        )
    components.append(
        QualityComponent(
            key="cash_flow_quality", label=COMPONENT_LABELS["cash_flow_quality"],
            score=_average([s.score for s in cash]),
            weight=WEIGHTS["cash_flow_quality"], signals=cash,
            detail="Whether reported profit shows up as cash.",
        )
    )

    # 6. Earnings consistency ------------------------------------------------
    consistency_signals: List[Signal] = []
    consistency = trend_map.get("earnings_consistency")
    if consistency and consistency.available:
        mapping = {"improving": 80.0, "flat": 65.0, "volatile": 35.0, "deteriorating": 12.0}
        consistency_signals.append(
            Signal(
                key="earnings_consistency", label="Earnings consistency",
                score=mapping.get(consistency.direction),
                detail=f"{consistency.explanation} ({consistency.periods_used} periods)",
            )
        )
    else:
        consistency_signals.append(
            Signal(
                key="earnings_consistency", label="Earnings consistency", score=None,
                detail=(
                    consistency.explanation
                    if consistency
                    else "not measured - needs at least three profit periods"
                ),
            )
        )
    components.append(
        QualityComponent(
            key="earnings_consistency", label=COMPONENT_LABELS["earnings_consistency"],
            score=_average([s.score for s in consistency_signals]),
            weight=WEIGHTS["earnings_consistency"], signals=consistency_signals,
            detail=(
                "Measured over the periods the provider serves - at most 4 annual or 5 "
                "quarterly - which is why this carries the smallest weight."
            ),
        )
    )

    # --- combine ------------------------------------------------------------
    available = [c for c in components if c.available]
    total_weight = sum(c.weight for c in components)
    covered_weight = sum(c.weight for c in available)
    coverage = covered_weight / total_weight if total_weight else 0.0

    if not available:
        score = None
    else:
        # Renormalise over what was actually measured, exactly as Phase 4 does.
        score = sum((c.score or 0.0) * c.weight for c in available) / covered_weight

    positives: List[str] = []
    negatives: List[str] = []
    for component in components:
        for signal in component.signals:
            if signal.score is None:
                continue
            if signal.score >= 70:
                positives.append(f"{signal.label}: {signal.detail}")
            elif signal.score <= 30:
                negatives.append(f"{signal.label}: {signal.detail}")

    missing = [
        f"{c.label} ({'; '.join(s.detail for s in c.signals if s.score is None)})"
        for c in components
        if not c.available
    ]
    missing += [
        f"{c.label}: {s.label} - {s.detail}"
        for c in components
        if c.available
        for s in c.signals
        if s.score is None
    ]

    confidence = (
        "high" if coverage >= 0.85 else ("medium" if coverage >= MIN_COVERAGE_FOR_CONFIDENCE else "low")
    )
    band = (
        "unscored" if score is None
        else "strong" if score >= 70
        else "adequate" if score >= 50
        else "weak" if score >= 30
        else "poor"
    )

    explanation = (
        (
            f"Quality score {score:.0f}/100 ({band}) from {len(available)} of "
            f"{len(components)} components, covering {coverage:.0%} of the weighting. "
            f"Missing components were dropped and the remaining weights renormalised, so "
            f"the score reflects only what the statements actually supported. "
            f"Basis: {latest.label} ({statements.kind}). {SCORE_DISCLAIMER}"
        )
        if score is not None
        else (
            "No component could be scored from the retrieved statements, so no quality "
            "score is produced."
        )
    )

    return QualityAssessment(
        symbol=symbol, score=None if score is None else round(score, 1), band=band,
        components=components, positives=positives, negatives=negatives,
        missing_data=missing, explanation=explanation, coverage=round(coverage, 3),
        confidence=confidence, period_label=latest.label, statement_kind=statements.kind,
    )
