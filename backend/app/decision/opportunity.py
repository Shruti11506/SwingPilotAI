"""Trade opportunity evaluation (section 2).

The question this engine answers is "how good is this opportunity?", which is
not the same question the scanner answers. The scanner ranks a universe on
measurable attributes; this reads the whole evidence file for one stock -
technical, fundamental, news, events, sector and market - and says how well
evidenced the opportunity is, what contradicts it, and what was never checked.

Deliberately not the highest scanner score: a stock can rank first on a screen
and still be a poor opportunity because the market is hostile, the volume did
not confirm, results are in three days, or half the evidence is missing. All
four of those move this score and none of them moves a scanner rank.

The opportunity score is a measure of evidence quality on 0-100. It is not a
probability of profit, not an expected return and not a position size.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from app.decision.classify import SetupClassification
from app.decision.inputs import DecisionInputs
from app.decision.safety import SafetyReport
from app.decision.signals import FusionResult

#: Component weights. Evidence of a setup carries most; the market environment
#: is next because it decides whether setups work at all this month.
WEIGHTS: Dict[str, float] = {
    "signal_evidence": 35.0,
    "setup_quality": 25.0,
    "market_alignment": 15.0,
    "entry_feasibility": 15.0,
    "evidence_completeness": 10.0,
}

DISCLAIMER = (
    "An evidence-quality score on 0-100 computed from the retrieved analysis. It is not a "
    "probability of profit, an expected return, or a position size."
)

_SETUP_QUALITY_SCORE = {"high": 85.0, "moderate": 55.0, "low": 25.0}
_STATUS_SCORE = {
    "CONFIRMED": 95.0,
    "TRIGGERED": 75.0,
    "APPROACHING_TRIGGER": 55.0,
    "DEVELOPING": 35.0,
    "FORMING": 20.0,
    "FAILED": 0.0,
    "INVALIDATED": 0.0,
    "EXPIRED": 5.0,
}


@dataclass
class OpportunityComponent:
    key: str
    label: str
    score: Optional[float]
    weight: float
    detail: str


@dataclass
class OpportunityEvaluation:
    symbol: str
    name: Optional[str] = None
    score: Optional[float] = None
    band: str = "unscored"
    components: List[OpportunityComponent] = field(default_factory=list)
    supporting_evidence: List[str] = field(default_factory=list)
    contradictory_evidence: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    missing_information: List[str] = field(default_factory=list)
    setup_quality: str = "none"
    setup_status: Optional[str] = None
    data_quality: str = ""
    coverage: float = 0.0
    confidence: str = "low"
    explanation: str = ""
    disclaimer: str = DISCLAIMER
    evaluated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def scored(self) -> bool:
        return self.score is not None


def _band(score: Optional[float]) -> str:
    if score is None:
        return "unscored"
    if score >= 75:
        return "well evidenced"
    if score >= 55:
        return "reasonably evidenced"
    if score >= 35:
        return "thinly evidenced"
    return "poorly evidenced"


def evaluate_opportunity(
    inputs: DecisionInputs,
    fusion: FusionResult,
    classification: SetupClassification,
    safety: SafetyReport,
) -> OpportunityEvaluation:
    """Score the opportunity from already-computed analysis. Never raises."""
    out = OpportunityEvaluation(symbol=inputs.symbol, name=inputs.name)
    out.coverage = fusion.coverage
    out.data_quality = safety.verdict
    out.missing_information = list(fusion.missing)
    for finding in safety.findings:
        if finding.severity in ("warning", "blocking"):
            out.risks.append(f"{finding.label}: {finding.detail}")

    primary = classification.primary
    out.setup_quality = primary.quality if primary else "none"
    out.setup_status = primary.status if primary else None

    components: List[OpportunityComponent] = []

    # --- 1. Weight of signal evidence ---------------------------------------
    if fusion.score is None:
        components.append(OpportunityComponent(
            "signal_evidence", "Weight of signal evidence", None,
            WEIGHTS["signal_evidence"],
            "No signal could be read, so there is no weight of evidence to score.",
        ))
    else:
        # Fusion runs -100..+100; only the bullish half is an opportunity for a
        # long, and a negative weight of evidence scores zero rather than being
        # folded into a mid-range number.
        score = max(0.0, min(100.0, (fusion.score + 20.0) / 70.0 * 100.0))
        components.append(OpportunityComponent(
            "signal_evidence", "Weight of signal evidence", round(score, 1),
            WEIGHTS["signal_evidence"],
            f"Fused signal {fusion.score:+.1f} ({fusion.label}) across "
            f"{len(fusion.available_signals)} signals.",
        ))

    # --- 2. Setup quality ----------------------------------------------------
    if primary is None:
        components.append(OpportunityComponent(
            "setup_quality", "Setup quality", None, WEIGHTS["setup_quality"],
            classification.conclusion,
        ))
    else:
        quality = _SETUP_QUALITY_SCORE[primary.quality]
        status = _STATUS_SCORE.get(primary.status, 20.0)
        components.append(OpportunityComponent(
            "setup_quality", "Setup quality", round((quality + status) / 2.0, 1),
            WEIGHTS["setup_quality"],
            f"{primary.name} is {primary.status} with {primary.quality} quality.",
        ))

    # --- 3. Market alignment -------------------------------------------------
    market = inputs.market
    if not market.available:
        components.append(OpportunityComponent(
            "market_alignment", "Market alignment", None, WEIGHTS["market_alignment"],
            market.unavailable_reason or "the market regime was not retrieved",
        ))
    else:
        score = 50.0 + (market.regime_score or 0.0) * 45.0
        if market.volatility_override:
            score = min(score, 30.0)
        if market.sector_rotation in ("leading", "improving"):
            score = min(100.0, score + 8.0)
        elif market.sector_rotation in ("weakening", "lagging"):
            score = max(0.0, score - 12.0)
        components.append(OpportunityComponent(
            "market_alignment", "Market alignment", round(max(0.0, min(100.0, score)), 1),
            WEIGHTS["market_alignment"],
            f"{market.regime_label or market.regime}"
            + (f", sector {market.sector_rotation}" if market.sector_rotation else "")
            + (", volatility override active" if market.volatility_override else ""),
        ))

    # --- 4. Entry feasibility ------------------------------------------------
    technical = inputs.technical
    if primary is None or technical is None:
        components.append(OpportunityComponent(
            "entry_feasibility", "Entry feasibility", None, WEIGHTS["entry_feasibility"],
            "No setup, so there is no entry to assess.",
        ))
    else:
        feasibility = _STATUS_SCORE.get(primary.status, 20.0)
        detail = f"The setup is {primary.status}."
        levels = (technical.trade_levels or {}).get(
            {"pullback_uptrend": "pullback", "trend_continuation": "continuation",
             "consolidation_breakout": "consolidation"}.get(primary.key, primary.key)
        )
        if levels is not None and levels.available and levels.distance_to_entry_pct is not None:
            distance = abs(levels.distance_to_entry_pct)
            feasibility = max(10.0, 100.0 - distance * 12.0)
            detail = f"Entry is {levels.distance_to_entry_pct:+.2f}% from the current price."
        elif levels is not None and levels.refused_because:
            feasibility = 15.0
            detail = f"No usable levels: {levels.refused_because[0]}"
        components.append(OpportunityComponent(
            "entry_feasibility", "Entry feasibility", round(feasibility, 1),
            WEIGHTS["entry_feasibility"], detail,
        ))

    # --- 5. Evidence completeness -------------------------------------------
    # When nothing was readable this is None, not 0.0. A zero here would be the
    # only scored component and would turn "nothing was checked" into a
    # confident "poorly evidenced" verdict.
    if not fusion.available_signals:
        components.append(OpportunityComponent(
            "evidence_completeness", "Evidence completeness", None,
            WEIGHTS["evidence_completeness"],
            "No signal could be read, so completeness cannot be measured.",
        ))
    else:
        components.append(OpportunityComponent(
            "evidence_completeness", "Evidence completeness", round(fusion.coverage * 100.0, 1),
            WEIGHTS["evidence_completeness"],
            f"{len(fusion.available_signals)} of {len(fusion.signals)} signals readable "
            f"({fusion.coverage * 100:.0f}% of the weighting).",
        ))

    out.components = components

    # --- weighted total, renormalised over what could be scored -------------
    scored = [c for c in components if c.score is not None]
    if not scored:
        out.explanation = (
            "No component could be scored, so there is no opportunity score. This is an "
            "absence of evidence, not a poor opportunity."
        )
        return out

    total_weight = sum(c.weight for c in scored)
    raw = sum(c.score * c.weight for c in scored) / total_weight

    # Safety findings reduce the score rather than being reported beside an
    # unchanged number, because a score that ignores stale data is misleading.
    out.score = round(max(0.0, min(100.0, raw * safety.confidence_factor)), 1)
    out.band = _band(out.score)

    # --- evidence -------------------------------------------------------------
    out.supporting_evidence.extend(fusion.agreements)
    for signal in fusion.bullish_signals:
        out.supporting_evidence.append(f"{signal.label}: {signal.detail}")
    if primary is not None:
        out.supporting_evidence.extend(primary.evidence[:3])

    for conflict in fusion.conflicts:
        out.contradictory_evidence.append(f"{conflict.headline} - {conflict.detail}")
    for signal in fusion.bearish_signals:
        out.contradictory_evidence.append(f"{signal.label}: {signal.detail}")
    for veto in fusion.vetoes:
        out.contradictory_evidence.append(f"{veto.headline} - {veto.detail}")
    if primary is not None:
        out.risks.extend(primary.risks)

    coverage_ok = fusion.coverage >= 0.7 and total_weight >= 60.0
    out.confidence = (
        "high" if coverage_ok and safety.confidence_factor >= 0.9 and not fusion.conflicts
        else "low" if fusion.coverage < 0.5 or safety.confidence_factor < 0.6
        else "medium"
    )

    out.explanation = " ".join([
        f"Opportunity {out.score:.1f}/100 ({out.band}), from "
        f"{len(scored)} of {len(components)} components "
        f"({total_weight:.0f} of {sum(WEIGHTS.values()):.0f} weight).",
        f"Setup: {classification.conclusion}",
        f"Safety: {safety.verdict}",
        (
            f"The data-quality factor of {safety.confidence_factor:.2f} reduced the score "
            f"from {raw:.1f}."
            if safety.confidence_factor < 1.0 else ""
        ),
        DISCLAIMER,
    ]).replace("  ", " ").strip()
    return out
