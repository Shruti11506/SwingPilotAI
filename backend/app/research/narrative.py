"""Deterministic explanation generator (Phase 5, step 11).

Step 11 asks for AI to interpret trends, explain performance and summarise
research. Enabling a model costs money, so it is off until the operator turns
it on (see app/research/ai.py). That leaves a question this module answers:
what does the user see in the meantime?

Not nothing, and not a model's guess. Every sentence below is assembled from
figures that were actually computed, by code that cannot invent a number: each
helper takes the analysis objects and formats what is in them. If a figure is
absent the sentence says it is absent. The result is drier than a model's prose
and it is always true, which is the right trade for financial research.

When AI interpretation is enabled, these same strings become the grounding
context handed to the model, so the model is summarising measured figures
rather than recalling a company from training data.
"""

from typing import List, Optional, Sequence

from app.fundamentals.quality import QualityAssessment
from app.fundamentals.redflags import RedFlagReport
from app.fundamentals.trends import TrendFinding
from app.fundamentals.valuation import ValuationAssessment
from app.news.dedupe import EventGroup
from app.research.combined import CombinedIntelligence


def _sentence(parts: Sequence[str]) -> str:
    return " ".join(p.strip() for p in parts if p and p.strip())


def explain_trends(findings: Sequence[TrendFinding], limit: int = 6) -> str:
    """What the multi-period series actually did, in order of informativeness."""
    measured = [f for f in findings if f.available]
    if not measured:
        return (
            "No financial trend could be measured. The provider returned too few periods for "
            "any series to establish a direction."
        )

    ranked = sorted(
        measured,
        key=lambda f: (
            {"deteriorating": 0, "volatile": 1, "improving": 2, "flat": 3}.get(f.direction, 4),
            -f.periods_used,
        ),
    )
    lines = [f"{f.label}: {f.direction}" + (f" ({f.strength})" if f.strength else "") + f". {f.explanation}" for f in ranked[:limit]]
    unmeasured = [f.label for f in findings if not f.available]
    tail = (
        f" Not measurable: {', '.join(unmeasured[:6])}."
        if unmeasured
        else ""
    )
    return _sentence(lines) + tail


def explain_quality(quality: Optional[QualityAssessment]) -> str:
    if quality is None:
        return "No quality assessment was produced."
    if quality.score is None:
        return quality.explanation

    strongest = max(
        (c for c in quality.components if c.available), key=lambda c: c.score or 0.0, default=None
    )
    weakest = min(
        (c for c in quality.components if c.available), key=lambda c: c.score or 0.0, default=None
    )
    parts = [quality.explanation]
    if strongest is not None and weakest is not None and strongest.key != weakest.key:
        parts.append(
            f"Strongest axis: {strongest.label} at {strongest.score:.0f}. Weakest: "
            f"{weakest.label} at {weakest.score:.0f}."
        )
    if quality.positives:
        parts.append(f"Supporting: {quality.positives[0]}.")
    if quality.negatives:
        parts.append(f"Against: {quality.negatives[0]}.")
    if quality.confidence == "low":
        parts.append(
            "Coverage was thin, so this score rests on a minority of the framework and should "
            "be read as provisional."
        )
    return _sentence(parts)


def explain_red_flags(report: Optional[RedFlagReport]) -> str:
    if report is None:
        return "No red-flag check was run."
    parts = [report.summary]
    for flag in report.flags[:4]:
        parts.append(f"[{flag.severity}] {flag.label}: {flag.explanation}")
    if report.checks_skipped:
        parts.append(
            f"Checks that could not run: "
            f"{'; '.join(f'{c.label} ({c.reason})' for c in report.checks_skipped[:3])}."
        )
    return _sentence(parts)


def explain_valuation(valuation: Optional[ValuationAssessment]) -> str:
    if valuation is None:
        return "No valuation assessment was produced."
    parts = [valuation.summary]
    withheld = [m for m in valuation.multiples if not m.available and m.reason]
    if withheld:
        parts.append(
            "Withheld: "
            + "; ".join(f"{m.label} ({m.reason})" for m in withheld[:3])
            + "."
        )
    for peer in valuation.peers:
        if peer.position:
            parts.append(
                f"{peer.label}: {peer.subject} against a peer median of {peer.peer_median} "
                f"across {peer.peer_count} peers - {peer.position}."
            )
    for historical in valuation.historical:
        if historical.position:
            parts.append(
                f"Against its own past period ends the current multiple is "
                f"{historical.position} (median {historical.sample_median}). "
                f"{historical.limitation or ''}"
            )
        elif historical.reason:
            parts.append(f"Historical comparison not available: {historical.reason}.")
    if valuation.risks:
        parts.append(valuation.risks[0])
    return _sentence(parts)


def explain_news(groups: Sequence[EventGroup], limit: int = 5) -> str:
    if not groups:
        return (
            "No company news was retrieved, so nothing is known about recent developments. "
            "That is a gap in coverage, not evidence of a quiet period."
        )
    ranked = sorted(
        groups,
        key=lambda g: (
            {"HIGH": 0, "MEDIUM": 1, "LOW": 2}[g.representative.impact],
            -(g.representative.article.published_at.timestamp() if g.representative.article.published_at else 0),
        ),
    )
    parts = [
        f"{len(groups)} distinct event(s) after grouping duplicate coverage.",
    ]
    for group in ranked[:limit]:
        analysis = group.representative
        parts.append(
            f"{analysis.article.title} - {analysis.classification.label}, {analysis.sentiment}, "
            f"{analysis.impact} impact, {analysis.horizon.lower()}, "
            f"{analysis.source_reliability.lower()}"
            + (f", corroborated by {group.source_count} outlets" if group.corroborated else "")
            + "."
        )
    return _sentence(parts)


def explain_combined(combined: CombinedIntelligence) -> str:
    """The sentence only the combined view can produce."""
    parts: List[str] = []
    for alignment in combined.alignments:
        prefix = {"agreement": "Agreement", "conflict": "Conflict", "caution": "Caution"}[alignment.kind]
        parts.append(f"{prefix} - {alignment.headline}: {alignment.detail}")
    if combined.data_gaps:
        parts.append(f"Data gaps: {'; '.join(combined.data_gaps[:4])}.")
    parts.append(combined.notice)
    return _sentence(parts)


def grounding_context(
    combined: CombinedIntelligence,
    trends: Sequence[TrendFinding],
    quality: Optional[QualityAssessment],
    red_flags: Optional[RedFlagReport],
    valuation: Optional[ValuationAssessment],
    news_groups: Sequence[EventGroup],
) -> str:
    """The measured-figures brief handed to the model when AI is enabled.

    Written as plain labelled facts rather than prose so the model has nothing
    to do but summarise: anything it adds beyond this is unsupported, and the
    prompt in ai.py says so explicitly.
    """
    sections = [
        f"SYMBOL: {combined.symbol}" + (f" ({combined.name})" if combined.name else ""),
        f"TECHNICAL: {explain_technical(combined)}",
        f"FINANCIAL TRENDS: {explain_trends(trends, limit=10)}",
        f"QUALITY: {explain_quality(quality)}",
        f"RED FLAGS: {explain_red_flags(red_flags)}",
        f"VALUATION: {explain_valuation(valuation)}",
        f"NEWS: {explain_news(news_groups, limit=8)}",
        f"CROSS-VIEW: {explain_combined(combined)}",
    ]
    return "\n\n".join(sections)


def explain_technical(combined: CombinedIntelligence) -> str:
    technical = combined.technical
    if technical.unavailable_reason:
        return technical.unavailable_reason
    parts = [
        f"Score {technical.score:.0f} ({technical.score_band})." if technical.score is not None else "No technical score.",
        f"Trend {technical.trend}." if technical.trend else "",
        f"Momentum {technical.momentum}." if technical.momentum else "",
        f"Volume {technical.volume}." if technical.volume else "",
        f"Structure {technical.structure}." if technical.structure else "",
        f"Volatility {technical.volatility}." if technical.volatility else "",
        f"Setup: {technical.setup_conclusion}." if technical.setup_conclusion else "",
        f"Support near {', '.join(f'{s:.2f}' for s in technical.support)}." if technical.support else "",
        f"Resistance near {', '.join(f'{r:.2f}' for r in technical.resistance)}." if technical.resistance else "",
        f"Data as of {technical.as_of} (delayed)." if technical.as_of else "",
    ]
    if technical.cannot_calculate:
        parts.append(f"Could not be calculated: {'; '.join(technical.cannot_calculate[:4])}.")
    return _sentence(parts)
