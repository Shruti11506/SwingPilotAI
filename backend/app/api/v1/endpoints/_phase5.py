"""Dataclass -> schema converters for the Phase 5 routes.

Kept in one place because five routes return overlapping structures and a
second copy of a converter is where drift starts. Each converter adds only the
computed properties the schema exposes (a label, a count, a narrative); it
never recomputes analysis.
"""

from dataclasses import asdict
from typing import Any, Dict, List, Optional, Sequence

from app.schemas import research as schema


def freshness(value) -> Optional[schema.FreshnessOut]:
    if value is None:
        return None
    return schema.FreshnessOut(
        retrieved_at=value.retrieved_at, data_timestamp=value.data_timestamp,
        reporting_period=value.reporting_period, label=value.label,
    )


def metric(value) -> schema.MetricOut:
    return schema.MetricOut(**asdict(value))


def metrics(values: Dict[str, Any]) -> Dict[str, schema.MetricOut]:
    return {key: metric(value) for key, value in (values or {}).items()}


def profile(value) -> schema.CompanyProfileOut:
    return schema.CompanyProfileOut(**asdict(value))


def holdings(value) -> Optional[schema.HoldingsOut]:
    return None if value is None else schema.HoldingsOut(**asdict(value))


def statement_set(value) -> schema.StatementSetOut:
    data = asdict(value)
    data["periods"] = [
        {**asdict(period), "label": period.label} for period in value.periods
    ]
    return schema.StatementSetOut(**data)


def metrics_bundle(payload: Dict[str, Any]) -> schema.MetricsOut:
    return schema.MetricsOut(
        symbol=payload["symbol"], kind=payload["kind"], period=payload.get("period"),
        coverage_note=payload.get("coverage_note"), source=payload.get("source") or "",
        freshness=freshness(payload.get("freshness")),
        metrics=metrics(payload.get("metrics") or {}),
        growth=metrics(payload.get("growth") or {}),
        ratio_series=payload.get("ratio_series") or {},
        statement_series=payload.get("statement_series") or {},
        unavailable_reason=payload.get("unavailable_reason"),
    )


def trend_finding(value) -> schema.TrendFindingOut:
    return schema.TrendFindingOut(**asdict(value))


def trends(
    symbol: str, kind: str, findings: Sequence, summary: Dict[str, int],
    narrative_text: str, coverage_note: Optional[str] = None,
) -> schema.TrendsOut:
    return schema.TrendsOut(
        symbol=symbol, kind=kind, findings=[trend_finding(f) for f in findings],
        summary=summary, narrative=narrative_text, coverage_note=coverage_note,
    )


def quality(value, narrative_text: str = "") -> Optional[schema.QualityOut]:
    if value is None:
        return None
    data = asdict(value)
    data["narrative"] = narrative_text
    return schema.QualityOut(**data)


def red_flags(value, narrative_text: str = "") -> Optional[schema.RedFlagsOut]:
    if value is None:
        return None
    data = asdict(value)
    data["counts"] = value.counts()
    data["highest_severity"] = value.highest_severity
    data["narrative"] = narrative_text
    return schema.RedFlagsOut(**data)


def valuation(value, narrative_text: str = "") -> Optional[schema.ValuationOut]:
    if value is None:
        return None
    data = asdict(value)
    data["narrative"] = narrative_text
    return schema.ValuationOut(**data)


def article(value) -> schema.NewsArticleOut:
    data = asdict(value)
    data["age_hours"] = value.age_hours
    return schema.NewsArticleOut(**data)


def news_analysis(value) -> schema.NewsAnalysisOut:
    data = asdict(value)
    data.pop("duplicate_of", None)
    data["article"] = article(value.article).model_dump()
    return schema.NewsAnalysisOut(**data)


def event_group(value) -> schema.EventGroupOut:
    return schema.EventGroupOut(
        key=value.key, representative=news_analysis(value.representative),
        source_count=value.source_count, corroborated=value.corroborated,
        best_tier=value.best_tier, attribution=dict(value.attribution),
        reasons=list(value.reasons), summary=value.summary,
        members=[article(m.article) for m in value.members],
    )


def news(
    symbol: str, grouped, fetched, narrative_text: str = ""
) -> schema.NewsOut:
    from app.news.dedupe import impact_counts, sentiment_counts

    groups = grouped.groups if grouped else []
    return schema.NewsOut(
        symbol=symbol,
        events=[event_group(g) for g in groups],
        article_count=len(fetched.articles) if fetched else 0,
        unique_events=len(groups),
        duplicates_removed=grouped.duplicates_removed if grouped else 0,
        sentiment_counts=sentiment_counts(groups) if groups else {},
        impact_counts=impact_counts(groups) if groups else {},
        providers_tried=list(fetched.providers_tried) if fetched else [],
        providers_failed=dict(fetched.providers_failed) if fetched else {},
        source=fetched.source if fetched else "",
        retrieved_at=fetched.retrieved_at if fetched else None,
        unavailable_reason=fetched.unavailable_reason if fetched else None,
        dedupe_note=grouped.note if grouped else "",
        narrative=narrative_text,
    )


def assessed_event(value) -> schema.AssessedEventOut:
    data = asdict(value)
    data["event"] = {
        key: val for key, val in asdict(value.event).items() if key not in ("symbol", "retrieved_at")
    }
    return schema.AssessedEventOut(**data)


def events(value, news_derived: Optional[List[Dict[str, str]]] = None) -> Optional[schema.EventsOut]:
    if value is None:
        return None
    return schema.EventsOut(
        symbol=value.symbol,
        upcoming=[assessed_event(a) for a in value.upcoming],
        past=[assessed_event(a) for a in value.past],
        unsupported=dict(value.unsupported), errors=dict(value.errors),
        source=value.source, retrieved_at=value.retrieved_at, summary=value.summary,
        unavailable_reason=value.unavailable_reason,
        event_risk_within_days=value.event_risk_within,
        news_derived=list(news_derived or []),
    )


def combined(value, narrative_text: str = "") -> Optional[schema.CombinedOut]:
    if value is None:
        return None
    data = asdict(value)
    data["narrative"] = narrative_text
    return schema.CombinedOut(**data)


def research_report(value, narratives: Optional[Dict[str, str]] = None) -> schema.ResearchReportOut:
    narratives = narratives or {}
    risks = asdict(value.risks)
    risks["total"] = value.risks.total
    return schema.ResearchReportOut(
        symbol=value.symbol, generated_at=value.generated_at,
        company=schema.CompanyOverviewOut(**asdict(value.company)),
        fundamental_summary=value.fundamental_summary,
        technical_summary=value.technical_summary,
        news_summary=value.news_summary, trend_summary=value.trend_summary,
        quality=quality(value.quality, narratives.get("quality", "")),
        red_flags=red_flags(value.red_flags, narratives.get("red_flags", "")),
        valuation=valuation(value.valuation, narratives.get("valuation", "")),
        events=events(value.events, value.news_events),
        combined=combined(value.combined, narratives.get("combined", "")),
        news_events=list(value.news_events),
        holdings=holdings(value.holdings),
        risks=schema.RiskOverviewOut(**risks),
        data_quality=schema.DataQualityOut(**asdict(value.data_quality)),
        conclusion=schema.ConclusionOut(**asdict(value.conclusion)),
        notice=value.notice,
    )


def comparison(value) -> schema.ComparisonOut:
    rows = []
    for row in value.rows:
        data = asdict(row)
        data["best"] = row.best
        rows.append(schema.ComparisonRowOut(**data))
    return schema.ComparisonOut(
        symbols=list(value.symbols), rows=rows, names=dict(value.names),
        red_flags=dict(value.red_flags), errors=dict(value.errors),
        notes=list(value.notes), disclaimer=value.disclaimer,
    )


def provider_health(value) -> schema.ProviderHealthOut:
    data = asdict(value)
    data["status"] = value.status
    return schema.ProviderHealthOut(**data)
