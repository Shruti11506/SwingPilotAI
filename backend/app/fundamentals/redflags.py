"""Financial red-flag detection (Phase 5, step 2).

Each flag carries severity, the metrics that produced it, the period it belongs
to, an explanation, and its confidence given the data behind it. Nothing is
inferred from a metric that was not retrieved.

The design point that matters most here: **a clean report is not the same as a
clean company.** Every check that could not run is listed in ``checks_skipped``
with its reason, and the summary says so, because "no red flags" read off a
half-retrieved statement set is the most dangerous output this module could
produce.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from app.data.fundamentals_base import UNSUPPORTED_METRICS, StatementSet
from app.fundamentals.metrics import growth_metric, period_metrics
from app.fundamentals.trends import TrendFinding

Severity = str  # "LOW" | "MEDIUM" | "HIGH"

SEVERITY_RANK = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}

# Thresholds, in one place so they can be argued with and tuned.
DE_MEDIUM, DE_HIGH = 1.5, 2.5
DEBT_GROWTH_MEDIUM, DEBT_GROWTH_HIGH = 30.0, 60.0
CASH_CONV_MEDIUM, CASH_CONV_HIGH = 0.6, 0.3
REVENUE_DECLINE_MEDIUM, REVENUE_DECLINE_HIGH = -5.0, -15.0
PROFIT_DECLINE_MEDIUM, PROFIT_DECLINE_HIGH = -10.0, -30.0
MARGIN_DROP_PP_MEDIUM, MARGIN_DROP_PP_HIGH = 2.0, 5.0
ROE_WEAK, ROE_POOR = 10.0, 5.0
COVERAGE_WEAK, COVERAGE_CRITICAL = 2.5, 1.5


@dataclass
class RedFlag:
    key: str
    label: str
    severity: Severity
    explanation: str
    period: Optional[str] = None
    #: The figures that triggered it, so the flag can be checked, not trusted.
    metrics: Dict[str, Optional[float]] = field(default_factory=dict)
    confidence: str = "medium"
    data_limitations: Optional[str] = None


@dataclass
class SkippedCheck:
    key: str
    label: str
    reason: str


@dataclass
class RedFlagReport:
    symbol: str
    flags: List[RedFlag] = field(default_factory=list)
    checks_performed: List[str] = field(default_factory=list)
    checks_skipped: List[SkippedCheck] = field(default_factory=list)
    summary: str = ""
    statement_kind: Optional[str] = None
    period_label: Optional[str] = None

    @property
    def highest_severity(self) -> Optional[Severity]:
        if not self.flags:
            return None
        return max(self.flags, key=lambda f: SEVERITY_RANK[f.severity]).severity

    def counts(self) -> Dict[str, int]:
        out = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for flag in self.flags:
            out[flag.severity] += 1
        return out


def _confidence_from_periods(count: int) -> str:
    return "high" if count >= 4 else ("medium" if count >= 3 else "low")


def detect_red_flags(
    symbol: str,
    statements: Optional[StatementSet],
    trends: Optional[Sequence[TrendFinding]] = None,
) -> RedFlagReport:
    report = RedFlagReport(symbol=symbol)

    # Checks that can never run with this provider, stated once and always.
    for key, reason in UNSUPPORTED_METRICS.items():
        if key.startswith("promoter"):
            report.checks_skipped.append(
                SkippedCheck(
                    key=f"{key}_decline",
                    label="Significant promoter holding decline",
                    reason=reason,
                )
            )

    if statements is None or not statements.ok or statements.latest is None:
        report.summary = (
            "No financial statements were retrieved, so no red-flag check could run. "
            "This is not a clean bill of health - nothing was examined."
        )
        report.checks_skipped.append(
            SkippedCheck(
                key="all_financial_checks",
                label="All statement-based checks",
                reason="no financial statements were retrieved for this symbol",
            )
        )
        return report

    latest = statements.latest
    metrics = period_metrics(latest)
    trend_map = {t.key: t for t in (trends or [])}
    periods = len(statements.periods)
    confidence = _confidence_from_periods(periods)
    report.statement_kind = statements.kind
    report.period_label = latest.label

    def skip(key: str, label: str, reason: str) -> None:
        report.checks_skipped.append(SkippedCheck(key=key, label=label, reason=reason))

    def performed(label: str) -> None:
        report.checks_performed.append(label)

    # 1 & 11. Leverage and balance-sheet integrity --------------------------
    de = metrics.get("debt_to_equity")
    if de and de.direction == "negative_equity":
        performed("Shareholder equity")
        report.flags.append(
            RedFlag(
                key="negative_equity", label="Negative shareholder equity", severity="HIGH",
                period=latest.label, metrics={k: v for k, v in de.inputs.items()},
                confidence=confidence,
                explanation=(
                    "Liabilities exceed assets attributable to shareholders. Leverage ratios "
                    "cannot be interpreted and the balance sheet is impaired."
                ),
            )
        )
    elif de and de.available and de.value is not None:
        performed("Debt to equity")
        if de.value >= DE_HIGH:
            report.flags.append(
                RedFlag(
                    key="high_debt", label="High debt", severity="HIGH", period=latest.label,
                    metrics={"debt_to_equity": round(de.value, 2), **de.inputs},
                    confidence=confidence,
                    explanation=(
                        f"Debt to equity is {de.value:.2f}x in {latest.label}, above the "
                        f"{DE_HIGH}x high-severity threshold. Leverage at this level amplifies "
                        f"any downturn in earnings."
                    ),
                )
            )
        elif de.value >= DE_MEDIUM:
            report.flags.append(
                RedFlag(
                    key="high_debt", label="Elevated debt", severity="MEDIUM", period=latest.label,
                    metrics={"debt_to_equity": round(de.value, 2), **de.inputs},
                    confidence=confidence,
                    explanation=(
                        f"Debt to equity is {de.value:.2f}x in {latest.label}, above the "
                        f"{DE_MEDIUM}x threshold."
                    ),
                )
            )
    else:
        skip("high_debt", "High debt", de.reason if de else "debt-to-equity not computed")

    coverage = metrics.get("interest_coverage")
    if coverage and coverage.available and coverage.value is not None:
        performed("Interest coverage")
        if coverage.value < COVERAGE_CRITICAL:
            report.flags.append(
                RedFlag(
                    key="weak_interest_coverage", label="Cannot comfortably service interest",
                    severity="HIGH", period=latest.label,
                    metrics={"interest_coverage": round(coverage.value, 2), **coverage.inputs},
                    confidence=confidence,
                    explanation=(
                        f"Operating profit covers interest only {coverage.value:.2f}x, below "
                        f"{COVERAGE_CRITICAL}x. A small earnings decline would leave interest "
                        f"uncovered."
                    ),
                )
            )
        elif coverage.value < COVERAGE_WEAK:
            report.flags.append(
                RedFlag(
                    key="weak_interest_coverage", label="Thin interest coverage",
                    severity="MEDIUM", period=latest.label,
                    metrics={"interest_coverage": round(coverage.value, 2), **coverage.inputs},
                    confidence=confidence,
                    explanation=(
                        f"Operating profit covers interest {coverage.value:.2f}x, below the "
                        f"{COVERAGE_WEAK}x comfort threshold."
                    ),
                )
            )
    else:
        skip(
            "weak_interest_coverage", "Interest coverage",
            coverage.reason if coverage else "interest coverage not computed",
        )

    # 2. Rapidly increasing debt --------------------------------------------
    debt_growth = growth_metric(statements, "total_debt", "Total debt")
    if debt_growth.available and debt_growth.value is not None:
        performed("Debt growth")
        if debt_growth.value >= DEBT_GROWTH_HIGH:
            severity = "HIGH"
        elif debt_growth.value >= DEBT_GROWTH_MEDIUM:
            severity = "MEDIUM"
        else:
            severity = None
        if severity:
            report.flags.append(
                RedFlag(
                    key="rising_debt", label="Rapidly increasing debt", severity=severity,
                    period=debt_growth.period, metrics={"debt_growth_pct": round(debt_growth.value, 1), **debt_growth.inputs},
                    confidence=confidence,
                    explanation=(
                        f"Total debt rose {debt_growth.value:+.1f}% ({debt_growth.period}). "
                        f"Borrowing growing faster than the business increases fixed "
                        f"obligations regardless of the current ratio."
                    ),
                )
            )
    else:
        skip("rising_debt", "Debt growth", debt_growth.reason or "not computed")

    # 3. Negative operating cash flow ---------------------------------------
    ocf_series = [(p.label, p.get("operating_cash_flow")) for p in statements.periods]
    usable_ocf = [(label, value) for label, value in ocf_series if value is not None]
    if usable_ocf:
        performed("Operating cash flow sign")
        negatives = [(label, value) for label, value in usable_ocf if value < 0]
        if negatives:
            latest_negative = usable_ocf[0][1] < 0
            report.flags.append(
                RedFlag(
                    key="negative_operating_cash_flow", label="Negative operating cash flow",
                    severity="HIGH" if latest_negative else "MEDIUM",
                    period=negatives[0][0],
                    metrics={label: value for label, value in negatives},
                    confidence=confidence,
                    explanation=(
                        f"Operating cash flow was negative in {len(negatives)} of "
                        f"{len(usable_ocf)} periods ({', '.join(l for l, _ in negatives)}). "
                        + (
                            "The most recent period is negative, so the business is currently "
                            "consuming cash from operations."
                            if latest_negative
                            else "The most recent period is positive, so this is a past rather "
                            "than a current problem."
                        )
                    ),
                )
            )
    else:
        skip(
            "negative_operating_cash_flow", "Operating cash flow sign",
            "operating cash flow was not reported for any retrieved period",
        )

    # 4. Weak cash conversion ------------------------------------------------
    conversion = trend_map.get("cash_conversion")
    conv_metric = metrics.get("cash_conversion")
    if conv_metric and conv_metric.available and conv_metric.value is not None:
        performed("Cash conversion")
        if conv_metric.value < CASH_CONV_HIGH:
            severity = "HIGH"
        elif conv_metric.value < CASH_CONV_MEDIUM:
            severity = "MEDIUM"
        else:
            severity = None
        if severity:
            report.flags.append(
                RedFlag(
                    key="weak_cash_conversion", label="Weak cash conversion", severity=severity,
                    period=latest.label,
                    metrics={"ocf_to_net_profit": round(conv_metric.value, 2), **conv_metric.inputs},
                    confidence=confidence,
                    explanation=(
                        f"Operating cash flow was {conv_metric.value:.2f}x net profit in "
                        f"{latest.label}. Reported profit is not arriving as cash."
                        + (f" {conversion.explanation}" if conversion and conversion.available else "")
                    ),
                )
            )
    else:
        skip(
            "weak_cash_conversion", "Cash conversion",
            conv_metric.reason if conv_metric else "not computed",
        )

    # 5 & 6. Declining revenue and profit -----------------------------------
    for field_name, label, medium, high, flag_key in (
        ("revenue", "Revenue", REVENUE_DECLINE_MEDIUM, REVENUE_DECLINE_HIGH, "declining_revenue"),
        ("net_income", "Net profit", PROFIT_DECLINE_MEDIUM, PROFIT_DECLINE_HIGH, "declining_profit"),
    ):
        metric = growth_metric(statements, field_name, label)
        if metric.available and metric.value is not None:
            performed(f"{label} growth")
            if metric.value <= high:
                severity = "HIGH"
            elif metric.value <= medium:
                severity = "MEDIUM"
            else:
                severity = None
            if severity:
                report.flags.append(
                    RedFlag(
                        key=flag_key, label=f"Declining {label.lower()}", severity=severity,
                        period=metric.period,
                        metrics={f"{field_name}_growth_pct": round(metric.value, 1), **metric.inputs},
                        confidence=confidence,
                        explanation=(
                            f"{label} fell {metric.value:.1f}% ({metric.period}), measured on a "
                            f"{statements.kind} basis."
                        ),
                    )
                )
        elif metric.direction in ("worsened_loss", "turned_positive"):
            performed(f"{label} growth")
            if metric.direction == "worsened_loss":
                report.flags.append(
                    RedFlag(
                        key=flag_key, label=f"Deepening {label.lower()} loss", severity="HIGH",
                        period=metric.period, metrics=dict(metric.inputs), confidence=confidence,
                        explanation=(
                            f"{label} was negative in both periods and fell further "
                            f"({metric.period}). A percentage is not quoted because growth from "
                            f"a loss base is not meaningful."
                        ),
                    )
                )
        else:
            skip(f"{flag_key}", f"{label} growth", metric.reason or "not computed")

    # 7. Margin deterioration ------------------------------------------------
    margin_trend = trend_map.get("net_margin_trend")
    if margin_trend and margin_trend.available:
        performed("Net margin trend")
        values = [v for _, v in margin_trend.evidence if v is not None]
        drop = (values[0] - values[-1]) if len(values) >= 2 else None
        if margin_trend.direction == "deteriorating" and drop is not None:
            severity = "HIGH" if drop >= MARGIN_DROP_PP_HIGH else ("MEDIUM" if drop >= MARGIN_DROP_PP_MEDIUM else "LOW")
            report.flags.append(
                RedFlag(
                    key="margin_deterioration", label="Margin deterioration", severity=severity,
                    period=f"{margin_trend.evidence[0][0]} to {margin_trend.evidence[-1][0]}",
                    metrics={"net_margin_change_pp": round(-drop, 2)},
                    confidence=margin_trend.confidence,
                    explanation=(
                        f"Net margin fell {drop:.2f} percentage points across "
                        f"{margin_trend.periods_used} periods. {margin_trend.explanation}"
                    ),
                )
            )
    else:
        skip(
            "margin_deterioration", "Net margin trend",
            margin_trend.explanation if margin_trend else "net margin series not available",
        )

    # 8. Poor returns on capital --------------------------------------------
    for key, label in (("roe", "Return on equity"), ("roce", "Return on capital employed")):
        metric = metrics.get(key)
        if metric and metric.available and metric.value is not None:
            performed(label)
            if metric.value < ROE_POOR:
                severity = "HIGH"
            elif metric.value < ROE_WEAK:
                severity = "MEDIUM"
            else:
                severity = None
            if severity:
                report.flags.append(
                    RedFlag(
                        key=f"poor_{key}", label=f"Poor {label.lower()}", severity=severity,
                        period=latest.label,
                        metrics={key: round(metric.value, 2), **metric.inputs},
                        confidence=confidence,
                        explanation=(
                            f"{label} was {metric.value:.2f}% in {latest.label}, below the "
                            f"{ROE_WEAK:.0f}% threshold. The business is earning little on the "
                            f"capital it employs."
                        ),
                    )
                )
        else:
            skip(f"poor_{key}", label, metric.reason if metric else "not computed")

    # 9. Profit growth without cash-flow support ----------------------------
    divergence = trend_map.get("profit_vs_cash_divergence")
    if divergence and divergence.available:
        performed("Profit vs cash-flow divergence")
        if divergence.direction == "deteriorating":
            report.flags.append(
                RedFlag(
                    key="profit_without_cash", label="Profit growth unsupported by cash flow",
                    severity="HIGH" if divergence.strength == "strong" else "MEDIUM",
                    period=statements.kind,
                    metrics={label: value for label, value in divergence.evidence if value is not None},
                    confidence=divergence.confidence,
                    explanation=divergence.explanation,
                )
            )
    else:
        skip(
            "profit_without_cash", "Profit vs cash-flow divergence",
            divergence.explanation if divergence else "needs both profit and cash-flow history",
        )

    # 12. Unusual financial changes -----------------------------------------
    for key in ("revenue_major_variation", "net_income_major_variation"):
        variation = trend_map.get(key)
        if variation and variation.available:
            performed(variation.label)
            report.flags.append(
                RedFlag(
                    key=key, label=variation.label, severity="LOW",
                    period=statements.kind,
                    metrics={label: value for label, value in variation.evidence if value is not None},
                    confidence=variation.confidence,
                    explanation=variation.explanation,
                    data_limitations=(
                        "A large swing can be seasonality, a one-off item or an accounting "
                        "change. This flag reports the swing; it does not diagnose the cause."
                    ),
                )
            )

    report.flags.sort(key=lambda f: -SEVERITY_RANK[f.severity])
    counts = report.counts()
    report.summary = (
        (
            f"{len(report.flags)} flag(s) raised: {counts['HIGH']} high, {counts['MEDIUM']} medium, "
            f"{counts['LOW']} low, from {len(report.checks_performed)} checks on {latest.label} "
            f"({statements.kind}). {len(report.checks_skipped)} check(s) could not run."
        )
        if report.flags
        else (
            f"No red flags from the {len(report.checks_performed)} check(s) that could run on "
            f"{latest.label} ({statements.kind}). {len(report.checks_skipped)} check(s) could not "
            f"run, so this is not a clean bill of health - see the skipped list."
        )
    )
    return report
