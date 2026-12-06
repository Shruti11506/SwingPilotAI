"""Stock research report (Phase 5, step 7).

The report is a *research* document, as the brief insists: an overall
assessment, strengths, weaknesses, risks, catalysts, what still needs
investigating, the data's quality, and what was missing. It is explicitly not a
trading recommendation, and it contains no buy/sell/hold field for a caller to
mistake for one.

The section most reports omit is the one that matters most here: everything
that could not be retrieved is carried as first-class content rather than
silently left blank, so a thin report looks thin.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

from app.data.fundamentals_base import (
    UNSUPPORTED_METRICS,
    CompanyProfile,
    Freshness,
    HoldingSnapshot,
)
from app.fundamentals.quality import QualityAssessment
from app.fundamentals.redflags import RedFlagReport
from app.fundamentals.trends import TrendFinding
from app.fundamentals.valuation import ValuationAssessment
from app.news.dedupe import DedupeResult, EventGroup
from app.news.events import EventIntelligence
from app.research import narrative
from app.research.combined import CombinedIntelligence

#: Conclusion lists are capped: the full evidence lives in the sections above,
#: and an uncapped list is where a report stops being read.
MAX_CONCLUSION_ITEMS = 8

REPORT_NOTICE = (
    "A research report assembled from retrieved data, not a trading recommendation. Scores "
    "are screening measures, not probabilities of profit. Figures are only as current as the "
    "last filing and the delayed price feed behind them."
)


@dataclass
class CompanyOverview:
    symbol: str
    name: Optional[str] = None
    exchange: Optional[str] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    market_cap: Optional[float] = None
    market_cap_band: Optional[str] = None
    currency: Optional[str] = None
    business_summary: Optional[str] = None
    retrieved_at: Optional[datetime] = None
    missing: List[str] = field(default_factory=list)


@dataclass
class RiskOverview:
    financial: List[str] = field(default_factory=list)
    valuation: List[str] = field(default_factory=list)
    technical: List[str] = field(default_factory=list)
    news: List[str] = field(default_factory=list)
    data: List[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.financial) + len(self.valuation) + len(self.technical) + len(self.news)


@dataclass
class DataQualityOverview:
    sources: List[str] = field(default_factory=list)
    freshness: Dict[str, str] = field(default_factory=dict)
    statement_periods: Optional[str] = None
    coverage_notes: List[str] = field(default_factory=list)
    unsupported: Dict[str, str] = field(default_factory=dict)
    provider_errors: Dict[str, str] = field(default_factory=dict)
    #: "good" | "partial" | "thin" - how much of the report rests on real data.
    verdict: str = "thin"
    detail: str = ""


@dataclass
class ResearchConclusion:
    overall_assessment: str = ""
    strengths: List[str] = field(default_factory=list)
    weaknesses: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    catalysts: List[str] = field(default_factory=list)
    needs_investigation: List[str] = field(default_factory=list)
    missing_information: List[str] = field(default_factory=list)
    data_quality: str = ""
    #: Set only when AI interpretation is enabled AND succeeded.
    ai_summary: Optional[str] = None
    ai_status: str = ""


@dataclass
class StockResearchReport:
    symbol: str
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    company: CompanyOverview = field(default_factory=lambda: CompanyOverview(symbol=""))
    fundamental_summary: str = ""
    technical_summary: str = ""
    news_summary: str = ""
    trend_summary: str = ""
    quality: Optional[QualityAssessment] = None
    red_flags: Optional[RedFlagReport] = None
    valuation: Optional[ValuationAssessment] = None
    events: Optional[EventIntelligence] = None
    combined: Optional[CombinedIntelligence] = None
    news_events: List[Dict[str, Any]] = field(default_factory=list)
    holdings: Optional[HoldingSnapshot] = None
    risks: RiskOverview = field(default_factory=RiskOverview)
    data_quality: DataQualityOverview = field(default_factory=DataQualityOverview)
    conclusion: ResearchConclusion = field(default_factory=ResearchConclusion)
    notice: str = REPORT_NOTICE


def _company_overview(
    symbol: str, profile: Optional[CompanyProfile], market_cap_band: Optional[str]
) -> CompanyOverview:
    if profile is None:
        return CompanyOverview(
            symbol=symbol,
            missing=["company profile was not retrieved"],
        )
    return CompanyOverview(
        symbol=symbol, name=profile.name, exchange=profile.exchange, sector=profile.sector,
        industry=profile.industry, market_cap=profile.market_cap,
        market_cap_band=market_cap_band, currency=profile.currency,
        business_summary=profile.business_summary, retrieved_at=profile.retrieved_at,
        missing=list(profile.missing),
    )


def _risks(
    red_flags: Optional[RedFlagReport],
    valuation: Optional[ValuationAssessment],
    combined: Optional[CombinedIntelligence],
    news_groups: Sequence[EventGroup],
    events: Optional[EventIntelligence],
) -> RiskOverview:
    out = RiskOverview()

    if red_flags is not None:
        out.financial = [
            f"[{f.severity}] {f.label} ({f.period or 'period n/a'}): {f.explanation}"
            for f in red_flags.flags
        ]
        out.data.extend(
            f"Check not run - {c.label}: {c.reason}" for c in red_flags.checks_skipped
        )
    else:
        out.data.append("No financial red-flag check was run.")

    if valuation is not None:
        out.valuation = list(valuation.risks)
        out.data.extend(valuation.limitations)

    if combined is not None:
        technical = combined.technical
        if technical.unavailable_reason:
            out.data.append(f"Technical analysis unavailable: {technical.unavailable_reason}")
        else:
            if technical.status and technical.status != "ok":
                out.technical.append(
                    f"Price data quality is '{technical.status}', so technical conclusions are "
                    f"weaker than they appear."
                )
            out.technical.extend(
                f"Invalidation: {i}" for i in technical.invalidation[:3]
            )
            if technical.volatility:
                out.technical.append(f"Volatility state: {technical.volatility}.")
            out.data.extend(f"Technical: {c}" for c in technical.cannot_calculate[:4])
        for alignment in combined.conflicts:
            out.technical.append(f"Cross-view conflict - {alignment.headline}: {alignment.detail}")

    for group in news_groups:
        analysis = group.representative
        if analysis.sentiment in ("NEGATIVE", "MIXED") and analysis.impact in ("HIGH", "MEDIUM"):
            out.news.append(
                f"[{analysis.impact}] {analysis.article.title} - "
                f"{analysis.classification.label}, {analysis.source_reliability}"
            )
    if events is not None:
        for assessed in events.upcoming:
            if assessed.potential_risk:
                out.news.append(
                    f"[{assessed.importance}] {assessed.event.title} {assessed.timing}: "
                    f"{assessed.potential_risk}"
                )
        out.data.extend(
            f"Event type not sourceable - {kind}: {reason}"
            for kind, reason in list(events.unsupported.items())[:4]
        )
    return out


def _data_quality(
    profile: Optional[CompanyProfile],
    quality: Optional[QualityAssessment],
    statement_coverage: Optional[str],
    news_result: Optional[DedupeResult],
    news_unavailable: Optional[str],
    events: Optional[EventIntelligence],
    technical_available: bool,
    provider_errors: Optional[Dict[str, str]],
    freshness: Optional[Dict[str, Freshness]] = None,
) -> DataQualityOverview:
    out = DataQualityOverview(unsupported=dict(UNSUPPORTED_METRICS))
    if profile is not None and profile.source:
        out.sources.append(profile.source)
    if events is not None and events.source and events.source not in out.sources:
        out.sources.append(events.source)
    out.provider_errors = dict(provider_errors or {})

    for name, value in (freshness or {}).items():
        out.freshness[name] = (
            f"{value.label}"
            + (f", reporting {value.reporting_period}" if value.reporting_period else "")
        )

    if quality is not None and quality.period_label:
        out.statement_periods = f"{quality.period_label} ({quality.statement_kind})"
    if statement_coverage:
        out.coverage_notes.append(statement_coverage)
    if events is not None and events.errors:
        out.coverage_notes.extend(f"{k}: {v}" for k, v in events.errors.items())
    if news_unavailable:
        out.coverage_notes.append(f"news: {news_unavailable}")

    have = [
        quality is not None and quality.score is not None,
        technical_available,
        bool(news_result and news_result.groups),
        bool(events and (events.upcoming or events.past)),
    ]
    present = sum(1 for h in have if h)
    out.verdict = "good" if present >= 4 else ("partial" if present >= 2 else "thin")
    out.detail = (
        f"{present} of 4 evidence sources returned usable data (financial statements, price "
        f"history, company news, dated corporate events). "
        + {
            "good": "The report rests on all four.",
            "partial": "Read the conclusions as partial - some sections are empty because "
                       "nothing was retrieved, not because there was nothing to report.",
            "thin": "Most of this report is missing data. Treat it as a coverage failure "
                    "rather than as a finding about the company.",
        }[out.verdict]
    )
    return out


def _conclusion(
    quality: Optional[QualityAssessment],
    red_flags: Optional[RedFlagReport],
    valuation: Optional[ValuationAssessment],
    combined: Optional[CombinedIntelligence],
    news_groups: Sequence[EventGroup],
    events: Optional[EventIntelligence],
    data_quality: DataQualityOverview,
    trends: Sequence[TrendFinding],
) -> ResearchConclusion:
    out = ResearchConclusion()

    if quality is not None and quality.positives:
        out.strengths.extend(quality.positives[:5])
    if combined is not None:
        out.strengths.extend(a.headline for a in combined.agreements)
        technical = combined.technical
        if technical.score is not None and technical.score >= 60:
            out.strengths.append(
                f"Technical score {technical.score:.0f} with trend {technical.trend}."
            )
    for finding in trends:
        if finding.direction == "improving" and finding.strength == "strong":
            out.strengths.append(f"{finding.label} improving across {finding.periods_used} periods.")

    if quality is not None and quality.negatives:
        out.weaknesses.extend(quality.negatives[:5])
    for finding in trends:
        if finding.direction == "deteriorating" and finding.strength == "strong":
            out.weaknesses.append(f"{finding.label} deteriorating: {finding.explanation}")

    if red_flags is not None:
        out.risks.extend(f"[{f.severity}] {f.label}" for f in red_flags.flags[:6])
    if valuation is not None:
        out.risks.extend(valuation.risks[:3])
    if combined is not None:
        out.risks.extend(f"{a.headline}" for a in combined.conflicts)

    for group in news_groups:
        analysis = group.representative
        if analysis.catalyst_or_risk in ("potential catalyst", "both a catalyst and a risk"):
            out.catalysts.append(
                f"{analysis.article.title} ({analysis.impact} impact, {analysis.horizon.lower()})"
            )
    if events is not None:
        out.catalysts.extend(
            f"{a.event.title} {a.timing} - {a.potential_catalyst}"
            for a in events.upcoming
            if a.potential_catalyst
        )

    # What a human should go and check - driven by what the data could not settle.
    if red_flags is not None:
        out.needs_investigation.extend(
            f"{c.label}: not checkable here ({c.reason})" for c in red_flags.checks_skipped[:4]
        )
    if combined is not None:
        out.needs_investigation.extend(
            f"{a.headline} - resolve before acting on either view" for a in combined.conflicts
        )
    for group in news_groups:
        analysis = group.representative
        if analysis.article.source_tier in ("aggregator", "unverified") and analysis.impact in ("HIGH", "MEDIUM"):
            out.needs_investigation.append(
                f"Confirm from a filing or company release: {analysis.article.title} "
                f"(currently {analysis.source_reliability.lower()})"
            )
    if quality is not None and quality.confidence == "low":
        out.needs_investigation.append(
            "Quality score rests on thin coverage; verify the statements from the company's "
            "own filings before relying on it."
        )

    if quality is not None:
        out.missing_information.extend(quality.missing_data[:6])
    out.missing_information.extend(data_quality.coverage_notes[:4])
    out.missing_information.extend(
        f"{k}: {v}" for k, v in list(data_quality.unsupported.items())[:3]
    )

    # Deduplicate and cap. Sixteen "strengths" is not a stronger case than
    # eight; it is a list nobody reads, and the evidence is in the sections.
    for name in ("strengths", "weaknesses", "risks", "catalysts", "needs_investigation", "missing_information"):
        seen: Dict[str, None] = {}
        for item in getattr(out, name):
            seen.setdefault(item, None)
        setattr(out, name, list(seen)[:MAX_CONCLUSION_ITEMS])

    out.data_quality = data_quality.detail

    # The assessment describes the evidence; it does not advise.
    pieces: List[str] = []
    if quality is not None and quality.score is not None:
        pieces.append(f"Financial quality screens at {quality.score:.0f}/100 ({quality.band})")
    else:
        pieces.append("Financial quality could not be scored")
    if combined is not None and combined.technical.score is not None:
        pieces.append(
            f"the chart scores {combined.technical.score:.0f} ({combined.technical.trend})"
        )
    else:
        pieces.append("the chart could not be scored")
    if red_flags is not None:
        counts = red_flags.counts()
        pieces.append(
            f"{counts['HIGH']} high and {counts['MEDIUM']} medium severity financial flag(s)"
        )
    if news_groups:
        pieces.append(f"{len(news_groups)} distinct news event(s) reviewed")
    else:
        pieces.append("no news was retrieved")

    out.overall_assessment = (
        ". ".join([", ".join(pieces[:-1]) + f" and {pieces[-1]}" if len(pieces) > 1 else pieces[0]])
        + ". "
        + (
            combined.conflicts[0].detail
            if combined is not None and combined.conflicts
            else "The three views do not contradict each other on the measured evidence."
        )
        + f" {data_quality.detail} {REPORT_NOTICE}"
    )
    return out


def build_research_report(
    symbol: str,
    profile: Optional[CompanyProfile],
    trends: Sequence[TrendFinding],
    quality: Optional[QualityAssessment],
    red_flags: Optional[RedFlagReport],
    valuation: Optional[ValuationAssessment],
    combined: Optional[CombinedIntelligence],
    news: Optional[DedupeResult],
    news_unavailable: Optional[str],
    events: Optional[EventIntelligence],
    holdings: Optional[HoldingSnapshot] = None,
    statement_coverage: Optional[str] = None,
    provider_errors: Optional[Dict[str, str]] = None,
    freshness: Optional[Dict[str, Freshness]] = None,
    news_derived_events: Optional[List[Dict[str, Any]]] = None,
) -> StockResearchReport:
    """Assemble the report from already-computed analysis. No fetching here."""
    groups: Sequence[EventGroup] = news.groups if news else []

    report = StockResearchReport(
        symbol=symbol,
        company=_company_overview(
            symbol, profile, valuation.market_cap_band if valuation else None
        ),
        quality=quality, red_flags=red_flags, valuation=valuation, events=events,
        combined=combined, holdings=holdings,
        news_events=list(news_derived_events or []),
    )

    report.trend_summary = narrative.explain_trends(trends)
    report.fundamental_summary = narrative._sentence(
        [
            narrative.explain_quality(quality),
            narrative.explain_red_flags(red_flags),
            narrative.explain_valuation(valuation),
        ]
    )
    report.technical_summary = (
        narrative.explain_technical(combined)
        if combined is not None
        else "No technical analysis was retrieved."
    )
    report.news_summary = narrative.explain_news(groups)

    report.risks = _risks(red_flags, valuation, combined, groups, events)
    report.data_quality = _data_quality(
        profile=profile, quality=quality, statement_coverage=statement_coverage,
        news_result=news, news_unavailable=news_unavailable, events=events,
        technical_available=bool(combined and combined.technical.score is not None),
        provider_errors=provider_errors, freshness=freshness,
    )
    report.conclusion = _conclusion(
        quality, red_flags, valuation, combined, groups, events, report.data_quality, trends
    )
    return report
