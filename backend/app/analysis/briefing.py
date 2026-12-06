"""Daily market briefing.

Every sentence is assembled from values the engines computed. There is no
language model here and no news integration in this phase, so the briefing never
explains *why* the market moved - only what the measurements say.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from app.analysis.breadth import BreadthResult
from app.analysis.regime import RegimeResult
from app.analysis.sectors import SectorAnalysis
from app.analysis.volatility import VolatilityResult


@dataclass
class BriefingSection:
    title: str
    lines: List[str] = field(default_factory=list)


@dataclass
class Briefing:
    as_of: Optional[str]
    headline: str
    sections: List[BriefingSection] = field(default_factory=list)
    disclaimer: str = (
        "Generated from calculated indicators only. No news, events or causes "
        "have been analysed in this phase. This is not a buy or sell signal."
    )


def build_briefing(
    regime: RegimeResult,
    index_summaries: List[dict],
    breadth: BreadthResult,
    sectors: SectorAnalysis,
    volatility: VolatilityResult,
    as_of: Optional[str],
) -> Briefing:
    headline = (
        f"{regime.label} — swing-trading stance: {regime.posture_label}"
        if regime.classification != "unavailable"
        else "Market regime unavailable — insufficient data"
    )
    briefing = Briefing(as_of=as_of, headline=headline)

    # --- Market overview ---------------------------------------------------
    overview = BriefingSection("Market overview")
    if index_summaries:
        for item in index_summaries[:4]:
            change = item.get("change_pct")
            if change is None:
                overview.lines.append(f"{item['name']}: data unavailable.")
            else:
                overview.lines.append(
                    f"{item['name']} {item['last_close']:,.2f} ({change:+.2f}% on the session), "
                    f"trend {item.get('trend_label', 'unknown').lower()}."
                )
    else:
        overview.lines.append("No index data was available from the provider.")
    if regime.score is not None:
        overview.lines.append(
            f"Regime score {regime.score:+.2f} at {regime.confidence:.0%} confidence."
        )
    briefing.sections.append(overview)

    # --- Breadth -----------------------------------------------------------
    section = BriefingSection("Breadth")
    if breadth.participation == "unavailable":
        section.lines.append("Breadth could not be calculated; constituent data was unavailable.")
    else:
        if breadth.advancing is not None and breadth.declining is not None:
            section.lines.append(
                f"{breadth.advancing} advancing versus {breadth.declining} declining"
                + (
                    f" (ratio {breadth.advance_decline_ratio})."
                    if breadth.advance_decline_ratio is not None
                    else "."
                )
            )
        for period in ("ema20", "ema50", "ema200"):
            value = breadth.pct_above_ema.get(period)
            if value is not None:
                section.lines.append(f"{value:.1f}% of constituents above {period.upper()}.")
        if breadth.new_52w_highs is not None:
            section.lines.append(
                f"{breadth.new_52w_highs} new 52-week highs against "
                f"{breadth.new_52w_lows} new lows."
            )
        section.lines.append(f"Participation reads as {breadth.participation_label.lower()}.")
    for note in breadth.unavailable:
        section.lines.append(f"Unavailable: {note}")
    briefing.sections.append(section)

    # --- Sector rotation ---------------------------------------------------
    section = BriefingSection("Sector rotation")
    if sectors.leading:
        section.lines.append(f"Leading: {', '.join(sectors.leading[:4])}.")
    if sectors.improving:
        section.lines.append(f"Improving: {', '.join(sectors.improving[:4])}.")
    if sectors.weakening:
        section.lines.append(f"Weakening: {', '.join(sectors.weakening[:4])}.")
    if sectors.lagging:
        section.lines.append(f"Lagging: {', '.join(sectors.lagging[:4])}.")
    if not section.lines:
        section.lines.append("Sector data was unavailable, so rotation could not be assessed.")
    briefing.sections.append(section)

    # --- Risk --------------------------------------------------------------
    section = BriefingSection("Risk")
    if volatility.classification == "unavailable":
        section.lines.append("Volatility could not be measured from the available data.")
    else:
        section.lines.append(f"Volatility environment: {volatility.label}.")
        if volatility.implication:
            section.lines.append(volatility.implication)
        if volatility.vix is not None:
            section.lines.append(f"India VIX {volatility.vix:.2f}.")
    if regime.volatility_override:
        section.lines.append(
            "Volatility is extreme enough to override the directional reading."
        )
    briefing.sections.append(section)

    # --- Swing trader outlook ---------------------------------------------
    section = BriefingSection("Swing trader outlook")
    section.lines.append(f"{regime.posture_label}: {regime.posture_detail}")
    section.lines.extend(_setup_guidance(regime, breadth, volatility))
    briefing.sections.append(section)

    return briefing


def _setup_guidance(
    regime: RegimeResult, breadth: BreadthResult, volatility: VolatilityResult
) -> List[str]:
    lines: List[str] = []

    if regime.posture == "aggressive":
        lines.append(
            "What deserves attention: continuation setups in leading sectors, "
            "pullbacks to rising moving averages."
        )
    elif regime.posture == "selective":
        lines.append(
            "What deserves attention: only setups with clear relative strength "
            "and a defined invalidation level."
        )
    elif regime.posture == "defensive":
        lines.append(
            "What deserves attention: protecting open positions. New longs need "
            "exceptional evidence in this environment."
        )
    else:
        lines.append("What deserves attention: patience. The measurements do not agree.")

    cautions: List[str] = []
    if breadth.participation in ("weak", "deteriorating"):
        cautions.append("breadth is not confirming the index")
    if volatility.classification in ("high", "extreme"):
        cautions.append("volatility is wide enough that ordinary stops get hit by noise")
    if regime.confidence < 1.0:
        cautions.append(f"only {regime.confidence:.0%} of the usual inputs were available")
    if cautions:
        lines.append("Causes for caution: " + "; ".join(cautions) + ".")
    return lines
