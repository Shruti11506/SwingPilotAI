"""Data quality and safety gate (section 16).

This runs before any decision is produced. Its job is to answer one question
honestly: is the evidence behind this decision good enough for the decision to
be actionable?

The gate never invents data and never blocks the whole analysis for a missing
section - it degrades what can still be said and records why. Two outcomes are
distinguished throughout, because conflating them is how a research tool starts
lying:

    "nothing is wrong with this stock"   vs   "nothing was checked"
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import List, Optional

from app.decision.inputs import DecisionInputs

#: Beyond this, the newest candle is too old to plan an entry from. Indian
#: markets close for weekends and holidays, so a few days is normal; a week
#: means something is wrong with the feed or the stock is not trading.
MAX_PRICE_AGE_DAYS = 5
#: Beyond this the price is stale enough that no plan may be actionable.
BLOCKING_PRICE_AGE_DAYS = 10
#: Minimum 20-day average traded value for a plan to be actionable, in rupees.
#: Below this a swing position cannot be entered or exited without moving the
#: price, whatever the chart says.
MIN_AVG_TRADED_VALUE = 20_000_000.0        # Rs 2 crore/day
#: Below this it is not tradable at all for this purpose.
CRITICAL_AVG_TRADED_VALUE = 5_000_000.0    # Rs 50 lakh/day
#: A high-importance corporate event this close makes a new entry a coin flip.
EVENT_BLACKOUT_DAYS = 3

SEVERITIES = ("info", "warning", "blocking")


@dataclass
class SafetyFinding:
    key: str
    label: str
    severity: str          # info | warning | blocking
    detail: str

    @property
    def blocking(self) -> bool:
        return self.severity == "blocking"


@dataclass
class SafetyReport:
    findings: List[SafetyFinding] = field(default_factory=list)
    checks_performed: List[str] = field(default_factory=list)
    checks_skipped: List[str] = field(default_factory=list)
    #: 0-1. Multiplies confidence, never the arithmetic of a price level.
    confidence_factor: float = 1.0
    price_age_days: Optional[int] = None
    verdict: str = ""

    @property
    def blocking_findings(self) -> List[SafetyFinding]:
        return [f for f in self.findings if f.blocking]

    @property
    def actionable(self) -> bool:
        """False means no plan from this data may be presented as actionable."""
        return not self.blocking_findings

    @property
    def warnings(self) -> List[SafetyFinding]:
        return [f for f in self.findings if f.severity == "warning"]

    def reasons(self) -> List[str]:
        return [f"{f.label}: {f.detail}" for f in self.findings]


def _price_age(as_of: Optional[date], today: Optional[date]) -> Optional[int]:
    """Calendar days between the newest session and today. None if undated."""
    if as_of is None:
        return None
    reference = today or datetime.now(timezone.utc).date()
    return (reference - as_of).days


def evaluate_safety(inputs: DecisionInputs, today: Optional[date] = None) -> SafetyReport:
    """Check the evidence behind a decision. Never raises."""
    report = SafetyReport()
    add = report.findings.append
    today = today or datetime.now(timezone.utc).date()

    # --- price and technical freshness --------------------------------------
    technical = inputs.technical
    if technical is None:
        reason = inputs.errors.get("technical", "no technical analysis was retrieved")
        add(SafetyFinding(
            "technical_missing", "Technical analysis unavailable", "blocking",
            f"{reason}. A swing entry cannot be planned without price structure.",
        ))
        report.checks_skipped.extend([
            "Price freshness", "Technical data freshness", "Missing indicators",
            "Invalid price levels", "Setup invalidation",
        ])
    else:
        report.checks_performed.append("Price freshness")
        age = _price_age(technical.as_of, today)
        report.price_age_days = age
        if age is None:
            add(SafetyFinding(
                "price_age_unknown", "Price date unknown", "warning",
                "The provider returned no session date, so the data's age cannot be checked.",
            ))
        elif age >= BLOCKING_PRICE_AGE_DAYS:
            add(SafetyFinding(
                "price_stale", "Price data stale", "blocking",
                f"The newest session is {age} days old ({technical.as_of}). Levels derived "
                f"from it may no longer exist.",
            ))
        elif age > MAX_PRICE_AGE_DAYS:
            add(SafetyFinding(
                "price_ageing", "Price data ageing", "warning",
                f"The newest session is {age} days old ({technical.as_of}). The market may "
                f"have been closed, or the stock may not be trading.",
            ))

        report.checks_performed.append("Trading status")
        if technical.price is None:
            add(SafetyFinding(
                "no_price", "No usable price", "blocking",
                "The provider returned no last price, so no level can be calculated.",
            ))
        elif technical.price <= 0:
            add(SafetyFinding(
                "invalid_price", "Invalid price", "blocking",
                f"The last price is {technical.price}, which cannot be used in any calculation.",
            ))

        report.checks_performed.append("Technical data freshness")
        if technical.status == "failed":
            add(SafetyFinding(
                "technical_failed", "Technical analysis failed", "blocking",
                "The technical engine could not complete, so there is nothing to decide on.",
            ))
        elif technical.status == "insufficient":
            add(SafetyFinding(
                "technical_insufficient", "Insufficient history", "blocking",
                f"Only {technical.candles_analysed} usable candles. Swing structure cannot be "
                f"read from this much history.",
            ))
        elif technical.status == "degraded":
            add(SafetyFinding(
                "technical_degraded", "Technical data degraded", "warning",
                "The data-quality gate marked this history degraded, so every reading "
                "derived from it carries less weight.",
            ))

        report.checks_performed.append("Missing indicators")
        if technical.cannot_calculate:
            add(SafetyFinding(
                "indicators_missing", "Indicators not calculated", "info",
                "Not calculated: " + "; ".join(technical.cannot_calculate[:4]),
            ))

        report.checks_performed.append("Setup invalidation")
        setups = technical.setups
        if setups is not None and not setups.valid_setups:
            add(SafetyFinding(
                "no_valid_setup", "No valid setup", "info",
                setups.conclusion
                + (f" ({'; '.join(setups.reasons_no_setup[:2])})" if setups.reasons_no_setup else ""),
            ))

    # --- liquidity -----------------------------------------------------------
    liquidity = inputs.liquidity
    if liquidity.avg_traded_value_20d is None:
        report.checks_skipped.append("Liquidity")
        add(SafetyFinding(
            "liquidity_unknown", "Liquidity not measured", "warning",
            liquidity.unavailable_reason
            or "20-day average traded value was not available, so tradability is unverified.",
        ))
    else:
        report.checks_performed.append("Liquidity")
        value = liquidity.avg_traded_value_20d
        if value < CRITICAL_AVG_TRADED_VALUE:
            add(SafetyFinding(
                "illiquid", "Insufficient liquidity", "blocking",
                f"20-day average traded value is about Rs {value / 1e7:.2f} crore a day. A "
                f"swing position could not be entered or exited without moving the price.",
            ))
        elif value < MIN_AVG_TRADED_VALUE:
            add(SafetyFinding(
                "thin_liquidity", "Thin liquidity", "warning",
                f"20-day average traded value is about Rs {value / 1e7:.2f} crore a day, below "
                f"the Rs {MIN_AVG_TRADED_VALUE / 1e7:.0f} crore comfort floor. Slippage is likely.",
            ))

    # --- fundamentals and news are context, never blocking ------------------
    if inputs.fundamental is None or inputs.fundamental.unavailable_reason:
        report.checks_skipped.append("Fundamental data availability")
        add(SafetyFinding(
            "fundamentals_missing", "Fundamentals unavailable", "warning",
            (inputs.fundamental.unavailable_reason if inputs.fundamental else None)
            or inputs.errors.get("fundamentals", "no financial statements were retrieved")
            or "no financial statements were retrieved",
        ))
    else:
        report.checks_performed.append("Fundamental data availability")

    if inputs.news is None or inputs.news.unavailable_reason:
        report.checks_skipped.append("News freshness")
        add(SafetyFinding(
            "news_missing", "News unavailable", "warning",
            (inputs.news.unavailable_reason if inputs.news else None)
            or inputs.errors.get("news", "no news provider returned anything")
            or "no news provider returned anything",
        ))
        add(SafetyFinding(
            "news_blind", "Adverse news cannot be ruled out", "info",
            "Nothing was retrieved, which is not the same as there being no adverse news.",
        ))
    else:
        report.checks_performed.append("News freshness")

    # --- provider failures ---------------------------------------------------
    if inputs.errors:
        report.checks_performed.append("Provider failures")
        add(SafetyFinding(
            "provider_errors", "Provider errors", "warning",
            "; ".join(f"{k}: {v}" for k, v in list(inputs.errors.items())[:4]),
        ))

    # --- upcoming high-impact events ----------------------------------------
    events = inputs.events
    if events is None:
        report.checks_skipped.append("Upcoming high-impact events")
    else:
        report.checks_performed.append("Upcoming high-impact events")
        days = events.event_risk_within
        if days is not None and 0 <= days <= EVENT_BLACKOUT_DAYS:
            next_event = events.next_event
            title = next_event.event.title if next_event else "a high-importance event"
            add(SafetyFinding(
                "event_blackout", "High-impact event imminent", "blocking",
                f"{title} is {days} day(s) away. A result or similar binary event can gap "
                f"price straight through a stop, so a new entry is not actionable now.",
            ))
        elif days is not None and days <= 10:
            add(SafetyFinding(
                "event_near", "Corporate event approaching", "warning",
                f"A high-importance event is {days} day(s) away. It is not a reason to avoid "
                f"the stock, but it is a reason the plan may not survive the week.",
            ))

    # --- confidence factor ---------------------------------------------------
    # Warnings reduce confidence; blocking findings stop actionability outright
    # rather than being priced into a number.
    penalty = 0.0
    for finding in report.findings:
        if finding.severity == "warning":
            penalty += 0.08
        elif finding.severity == "blocking":
            penalty += 0.25
    report.confidence_factor = max(0.2, round(1.0 - penalty, 3))

    blocking = report.blocking_findings
    if blocking:
        report.verdict = (
            f"Not actionable: {len(blocking)} blocking issue(s) - "
            + "; ".join(f.label for f in blocking)
        )
    elif report.warnings:
        report.verdict = (
            f"Usable with {len(report.warnings)} caveat(s) - "
            + "; ".join(f.label for f in report.warnings[:3])
        )
    else:
        report.verdict = (
            f"All {len(report.checks_performed)} safety checks passed on the retrieved data."
        )
    return report
