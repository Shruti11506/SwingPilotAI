"""Combined technical + fundamental + news intelligence (Phase 5, step 6).

This module merges three independent views of one company into a structure the
future orchestrator can consume. It deliberately stops short of a decision:

    NO BUY / SELL / HOLD VERDICT IS PRODUCED HERE.

That is Phase 6's job, and producing one early would be the worst kind of
feature creep - a recommendation nobody asked for, derived from a screening
score, presented with the authority of the report around it.

What this module *does* add beyond concatenating the three sections is the part
that only exists when you hold them together: **agreement and conflict.** A
strong chart on a company with a HIGH red flag is the single most useful thing
a combined view can tell you, and neither the technical engine nor the
fundamental engine can see it alone.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence

from app.fundamentals.quality import QualityAssessment
from app.fundamentals.redflags import RedFlagReport
from app.fundamentals.valuation import ValuationAssessment
from app.news.dedupe import DedupeResult, EventGroup, impact_counts, sentiment_counts
from app.news.events import EventIntelligence

NO_DECISION_NOTICE = (
    "This is combined research intelligence, not a trade decision. No buy, sell or hold "
    "verdict is produced, no position size is implied, and a high score on any axis is not "
    "a prediction. Phase 6 is where a decision engine would consume this."
)

#: An upcoming high-importance event inside this window is called out against
#: any technical setup, because a swing held through results is an event bet.
EVENT_CONFLICT_DAYS = 10


@dataclass
class Alignment:
    """One place the three views agree or disagree, with both sides stated."""

    key: str
    kind: str  # "agreement" | "conflict" | "caution"
    headline: str
    detail: str
    views: List[str] = field(default_factory=list)


@dataclass
class TechnicalView:
    """Flattened from the Phase 4 report so this module never re-derives it."""

    status: Optional[str] = None
    trend: Optional[str] = None
    momentum: Optional[str] = None
    volume: Optional[str] = None
    structure: Optional[str] = None
    volatility: Optional[str] = None
    support: List[float] = field(default_factory=list)
    resistance: List[float] = field(default_factory=list)
    score: Optional[float] = None
    score_band: Optional[str] = None
    setup_conclusion: Optional[str] = None
    valid_setups: List[str] = field(default_factory=list)
    entry_context: List[str] = field(default_factory=list)
    invalidation: List[str] = field(default_factory=list)
    cannot_calculate: List[str] = field(default_factory=list)
    as_of: Optional[str] = None
    unavailable_reason: Optional[str] = None


@dataclass
class FundamentalView:
    quality_score: Optional[float] = None
    quality_band: Optional[str] = None
    revenue_growth: Optional[float] = None
    profit_growth: Optional[float] = None
    operating_margin: Optional[float] = None
    net_margin: Optional[float] = None
    roe: Optional[float] = None
    roce: Optional[float] = None
    debt_to_equity: Optional[float] = None
    cash_conversion: Optional[float] = None
    valuation_summary: Optional[str] = None
    red_flag_counts: Dict[str, int] = field(default_factory=dict)
    high_severity_flags: List[str] = field(default_factory=list)
    period_label: Optional[str] = None
    statement_kind: Optional[str] = None
    missing: List[str] = field(default_factory=list)
    unavailable_reason: Optional[str] = None


@dataclass
class NewsView:
    event_count: int = 0
    article_count: int = 0
    sentiment_counts: Dict[str, int] = field(default_factory=dict)
    impact_counts: Dict[str, int] = field(default_factory=dict)
    positive_catalysts: List[str] = field(default_factory=list)
    negative_catalysts: List[str] = field(default_factory=list)
    high_impact: List[str] = field(default_factory=list)
    upcoming_events: List[str] = field(default_factory=list)
    event_risk_within_days: Optional[int] = None
    unavailable_reason: Optional[str] = None
    note: Optional[str] = None


@dataclass
class CombinedIntelligence:
    symbol: str
    name: Optional[str] = None
    technical: TechnicalView = field(default_factory=TechnicalView)
    fundamental: FundamentalView = field(default_factory=FundamentalView)
    news: NewsView = field(default_factory=NewsView)
    alignments: List[Alignment] = field(default_factory=list)
    data_gaps: List[str] = field(default_factory=list)
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    notice: str = NO_DECISION_NOTICE

    @property
    def conflicts(self) -> List[Alignment]:
        return [a for a in self.alignments if a.kind == "conflict"]

    @property
    def agreements(self) -> List[Alignment]:
        return [a for a in self.alignments if a.kind == "agreement"]


# --------------------------------------------------------------------------- #
# Flatteners
# --------------------------------------------------------------------------- #
def technical_view(report, unavailable_reason: Optional[str] = None) -> TechnicalView:
    """Read the Phase 4 TechnicalReport without importing its internals."""
    if report is None:
        return TechnicalView(
            unavailable_reason=unavailable_reason or "No technical analysis was retrieved."
        )

    out = TechnicalView(
        status=report.status,
        score=report.score.total if report.score else None,
        score_band=getattr(report.score, "band", None) if report.score else None,
        cannot_calculate=list(report.cannot_calculate),
        as_of=report.as_of.isoformat() if report.as_of else None,
    )
    if report.trend:
        out.trend = report.trend.label
    if report.momentum:
        out.momentum = getattr(report.momentum, "label", None) or getattr(report.momentum, "classification", None)
    if report.volume:
        out.volume = getattr(report.volume, "label", None) or getattr(report.volume, "classification", None)
    if report.structure:
        out.structure = getattr(report.structure, "label", None) or getattr(report.structure, "classification", None)
    if report.volatility:
        out.volatility = getattr(report.volatility, "label", None) or getattr(report.volatility, "classification", None)
    if report.levels:
        out.support = [
            getattr(z, "centre", None) or getattr(z, "mid", None)
            for z in getattr(report.levels, "supports", [])[:3]
        ]
        out.resistance = [
            getattr(z, "centre", None) or getattr(z, "mid", None)
            for z in getattr(report.levels, "resistances", [])[:3]
        ]
        out.support = [s for s in out.support if s is not None]
        out.resistance = [r for r in out.resistance if r is not None]
    if report.setups:
        out.setup_conclusion = report.setups.conclusion
        out.valid_setups = [s.name for s in report.setups.valid_setups]
        for setup in report.setups.valid_setups:
            out.entry_context.extend(setup.conditions_to_confirm)
            if setup.invalidation:
                out.invalidation.append(setup.invalidation)
    for key, levels in (report.trade_levels or {}).items():
        entry = getattr(levels, "entry", None)
        stop = getattr(levels, "stop", None)
        if entry is not None and stop is not None:
            out.entry_context.append(f"{key}: conditional entry {entry}, invalidation {stop}")
    return out


def fundamental_view(
    quality: Optional[QualityAssessment],
    metrics: Optional[Dict] = None,
    growth: Optional[Dict] = None,
    valuation: Optional[ValuationAssessment] = None,
    red_flags: Optional[RedFlagReport] = None,
    unavailable_reason: Optional[str] = None,
) -> FundamentalView:
    out = FundamentalView(unavailable_reason=unavailable_reason)
    if quality is not None:
        out.quality_score = quality.score
        out.quality_band = quality.band
        out.period_label = quality.period_label
        out.statement_kind = quality.statement_kind
        out.missing = list(quality.missing_data)

    def pick(source: Optional[Dict], key: str) -> Optional[float]:
        metric = (source or {}).get(key)
        return metric.value if metric is not None and metric.available else None

    out.revenue_growth = pick(growth, "revenue_growth")
    out.profit_growth = pick(growth, "net_income_growth")
    for key in ("operating_margin", "net_margin", "roe", "roce", "debt_to_equity", "cash_conversion"):
        setattr(out, key, pick(metrics, key))

    if valuation is not None:
        out.valuation_summary = valuation.summary
    if red_flags is not None:
        out.red_flag_counts = red_flags.counts()
        out.high_severity_flags = [f.label for f in red_flags.flags if f.severity == "HIGH"]
    return out


def news_view(
    deduped: Optional[DedupeResult],
    events: Optional[EventIntelligence],
    article_count: int = 0,
    unavailable_reason: Optional[str] = None,
) -> NewsView:
    out = NewsView(unavailable_reason=unavailable_reason, article_count=article_count)
    groups: Sequence[EventGroup] = deduped.groups if deduped else []
    if groups:
        out.event_count = len(groups)
        out.sentiment_counts = sentiment_counts(groups)
        out.impact_counts = impact_counts(groups)
        out.note = deduped.note if deduped else None
        for group in groups:
            analysis = group.representative
            label = f"{analysis.article.title} [{analysis.impact} impact, {analysis.source_reliability}]"
            if analysis.sentiment == "POSITIVE":
                out.positive_catalysts.append(label)
            elif analysis.sentiment == "NEGATIVE":
                out.negative_catalysts.append(label)
            elif analysis.sentiment == "MIXED":
                out.positive_catalysts.append(f"{label} (mixed)")
                out.negative_catalysts.append(f"{label} (mixed)")
            if analysis.impact == "HIGH":
                out.high_impact.append(label)

    if events is not None:
        out.upcoming_events = [
            f"{a.event.title} {a.timing} ({a.event.status}, {a.importance} importance)"
            for a in events.upcoming[:6]
        ]
        out.event_risk_within_days = events.event_risk_within
        # A missing event CALENDAR is not missing NEWS. Copying the calendar's
        # reason into this field made a stock with retrieved headlines report
        # "news unavailable", both here and to every consumer downstream, so the
        # calendar gap is only reported when there is no news either.
        if events.unavailable_reason and not out.upcoming_events and not groups:
            out.unavailable_reason = (
                f"{out.unavailable_reason + ' ' if out.unavailable_reason else ''}"
                f"{events.unavailable_reason}"
            )
        elif events.unavailable_reason and not out.upcoming_events:
            out.note = (
                f"{out.note + ' ' if out.note else ''}"
                f"No corporate-event calendar was retrieved: {events.unavailable_reason}"
            )
    return out


# --------------------------------------------------------------------------- #
# The part that only exists when the three are held together
# --------------------------------------------------------------------------- #
def find_alignments(
    technical: TechnicalView, fundamental: FundamentalView, news: NewsView
) -> List[Alignment]:
    out: List[Alignment] = []
    tech_strong = technical.score is not None and technical.score >= 60
    tech_weak = technical.score is not None and technical.score <= 40
    fund_strong = fundamental.quality_score is not None and fundamental.quality_score >= 60
    fund_weak = fundamental.quality_score is not None and fundamental.quality_score <= 40

    if tech_strong and fund_strong:
        out.append(
            Alignment(
                key="tech_fund_agree_positive", kind="agreement",
                headline="Chart and financials point the same way",
                detail=(
                    f"Technical score {technical.score:.0f} ({technical.trend or 'trend n/a'}) "
                    f"alongside a quality score of {fundamental.quality_score:.0f} "
                    f"({fundamental.quality_band}). Both views are constructive, which is the "
                    f"case where a technical setup has fundamental support behind it."
                ),
                views=["technical", "fundamental"],
            )
        )
    if tech_weak and fund_weak:
        out.append(
            Alignment(
                key="tech_fund_agree_negative", kind="agreement",
                headline="Chart and financials are both weak",
                detail=(
                    f"Technical score {technical.score:.0f} and quality score "
                    f"{fundamental.quality_score:.0f}. Nothing here is in disagreement; both "
                    f"views are negative."
                ),
                views=["technical", "fundamental"],
            )
        )
    if tech_strong and fund_weak:
        out.append(
            Alignment(
                key="strong_chart_weak_financials", kind="conflict",
                headline="Strong chart, weak financials",
                detail=(
                    f"The chart scores {technical.score:.0f} while the financials score "
                    f"{fundamental.quality_score:.0f} ({fundamental.quality_band}). Price is "
                    f"moving without fundamental support, so the move depends on sentiment or "
                    f"on information not in the statements. Needs investigation before it is "
                    f"treated as a quality holding."
                ),
                views=["technical", "fundamental"],
            )
        )
    if tech_weak and fund_strong:
        out.append(
            Alignment(
                key="weak_chart_strong_financials", kind="conflict",
                headline="Weak chart, strong financials",
                detail=(
                    f"The financials score {fundamental.quality_score:.0f} while the chart "
                    f"scores {technical.score:.0f}. A good business whose price is falling is "
                    f"either an opportunity or a signal that the market knows something the "
                    f"last filing does not show. The news section is where to look next."
                ),
                views=["technical", "fundamental"],
            )
        )

    if technical.valid_setups and fundamental.high_severity_flags:
        out.append(
            Alignment(
                key="setup_with_high_flags", kind="conflict",
                headline="Valid technical setup on a company with high-severity red flags",
                detail=(
                    f"Setup(s) {', '.join(technical.valid_setups)} on a company carrying "
                    f"{len(fundamental.high_severity_flags)} high-severity financial flag(s): "
                    f"{'; '.join(fundamental.high_severity_flags)}. The chart does not price "
                    f"balance-sheet risk until it does, usually in a gap."
                ),
                views=["technical", "fundamental"],
            )
        )

    if technical.valid_setups and news.event_risk_within_days is not None and 0 <= news.event_risk_within_days <= EVENT_CONFLICT_DAYS:
        out.append(
            Alignment(
                key="setup_into_event", kind="caution",
                headline="Technical setup running into a scheduled high-importance event",
                detail=(
                    f"A high-importance corporate event is {news.event_risk_within_days} day(s) "
                    f"away while {', '.join(technical.valid_setups)} is active. Holding through "
                    f"it converts a chart trade into an event bet, and a gap can pass straight "
                    f"through an invalidation level."
                ),
                views=["technical", "news"],
            )
        )

    negative_news = news.sentiment_counts.get("NEGATIVE", 0)
    positive_news = news.sentiment_counts.get("POSITIVE", 0)
    if tech_strong and negative_news > positive_news and negative_news >= 2:
        out.append(
            Alignment(
                key="strong_chart_negative_news", kind="conflict",
                headline="Rising price against predominantly negative news",
                detail=(
                    f"{negative_news} negative versus {positive_news} positive news event(s) "
                    f"while the chart scores {technical.score:.0f}. Either the market is "
                    f"discounting the news, or the price has not yet reacted."
                ),
                views=["technical", "news"],
            )
        )
    if fund_strong and news.high_impact and negative_news >= 1:
        out.append(
            Alignment(
                key="good_financials_bad_news", kind="caution",
                headline="High-impact negative news on otherwise sound financials",
                detail=(
                    f"The last statements score {fundamental.quality_score:.0f}, but "
                    f"{len(news.high_impact)} high-impact news event(s) are more recent than "
                    f"those statements. News leads the filings; the figures have not caught up."
                ),
                views=["fundamental", "news"],
            )
        )

    if not out:
        out.append(
            Alignment(
                key="no_alignment", kind="caution",
                headline="Not enough measured signal to compare the three views",
                detail=(
                    "One or more views had too little data to score, so no agreement or "
                    "conflict is claimed. Absence of a conflict here is not confirmation."
                ),
                views=[
                    name
                    for name, view in (
                        ("technical", technical.score),
                        ("fundamental", fundamental.quality_score),
                        ("news", news.event_count or None),
                    )
                    if view is None
                ],
            )
        )
    return out


def build_combined(
    symbol: str,
    name: Optional[str],
    technical: TechnicalView,
    fundamental: FundamentalView,
    news: NewsView,
) -> CombinedIntelligence:
    combined = CombinedIntelligence(
        symbol=symbol, name=name, technical=technical, fundamental=fundamental, news=news
    )
    combined.alignments = find_alignments(technical, fundamental, news)

    for label, reason in (
        ("technical analysis", technical.unavailable_reason),
        ("fundamental analysis", fundamental.unavailable_reason),
        ("news", news.unavailable_reason),
    ):
        if reason:
            combined.data_gaps.append(f"{label}: {reason}")
    combined.data_gaps.extend(f"technical: {c}" for c in technical.cannot_calculate[:6])
    combined.data_gaps.extend(f"fundamental: {m}" for m in fundamental.missing[:6])
    return combined
