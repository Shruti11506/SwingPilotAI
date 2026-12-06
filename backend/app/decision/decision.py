"""Trade decision classification (section 7).

Six states, and the rules that produce each one are written out below rather
than buried in a score threshold. The engine must be able to reject everything,
so REJECTED and NO_TRADE are reachable from several directions and no path
forces a trade.

    STRONG_CANDIDATE     strong evidence, a confirmed high-quality setup, a
                         validated plan clearing its risk/reward threshold, the
                         critic passing, and no blocking safety finding.
    CANDIDATE            a validated plan worth considering, but with weaker
                         confirmation, a critic caution, or a thinner evidence
                         base.
    WATCHLIST            the stock is interesting and the setup is real, but
                         the entry conditions are not met yet.
    WAIT_FOR_CONFIRMATION a setup exists and one or more NAMED conditions must
                         be satisfied before an entry can be considered.
    NO_TRADE             nothing here justifies a trade: no setup, no evidence,
                         or an environment in which the setup does not deserve
                         to be taken.
    REJECTED             a specific unacceptable issue - an invalidated setup,
                         a failed plan, poor risk/reward, stale data, illiquidity,
                         a critic FAIL, or a veto.

The classification describes the evidence as it stands now. It is not a
prediction and it says nothing about future performance.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

from app.decision.classify import SetupClassification
from app.decision.critic import CriticReport
from app.decision.inputs import DecisionInputs
from app.decision.levels import TradeLevelPlan
from app.decision.opportunity import OpportunityEvaluation
from app.decision.safety import SafetyReport
from app.decision.signals import FusionResult

DECISIONS = (
    "STRONG_CANDIDATE",
    "CANDIDATE",
    "WATCHLIST",
    "WAIT_FOR_CONFIRMATION",
    "NO_TRADE",
    "REJECTED",
)

DEFINITIONS = {
    "STRONG_CANDIDATE": (
        "Strong evidence, a confirmed high-quality setup, a validated plan that clears its "
        "risk/reward threshold, no critic objection and no blocking data issue."
    ),
    "CANDIDATE": (
        "A validated plan worth further consideration, with some uncertainty: weaker "
        "confirmation, a critic caution, or a thinner evidence base."
    ),
    "WATCHLIST": (
        "A real setup on an interesting stock whose entry conditions are not satisfied yet."
    ),
    "WAIT_FOR_CONFIRMATION": (
        "A setup exists and specific named conditions must be met before an entry can be "
        "considered."
    ),
    "NO_TRADE": (
        "Nothing here justifies a trade: no setup, insufficient evidence, or an environment "
        "in which this setup does not deserve to be taken."
    ),
    "REJECTED": (
        "A specific unacceptable issue was found, so the candidate is set aside rather than "
        "merely downgraded."
    ),
}

#: Opportunity score floors. They are necessary, never sufficient.
STRONG_MIN_OPPORTUNITY = 65.0
CANDIDATE_MIN_OPPORTUNITY = 45.0
#: Below this there is not enough evidence to act on anything.
MIN_EVIDENCE_COVERAGE = 0.45

#: Blocking safety findings that mean "nothing was analysed" rather than
#: "something is wrong with this candidate". The distinction matters: the first
#: is an absence of evidence and belongs in NO_TRADE, the second is a specific
#: adverse fact about the candidate and belongs in REJECTED.
ABSENCE_KEYS = {"technical_missing", "no_price", "technical_failed", "technical_insufficient"}

ACTIONABLE = ("STRONG_CANDIDATE", "CANDIDATE")

NOT_A_FORECAST = (
    "A classification of the evidence as it stands, not a prediction. It does not say what "
    "the price will do and it is not a guarantee of any outcome."
)


@dataclass
class TradeDecision:
    symbol: str
    decision: str = "NO_TRADE"
    definition: str = ""
    rationale: str = ""
    primary_reasons: List[str] = field(default_factory=list)
    blocking_reasons: List[str] = field(default_factory=list)
    conditions_to_satisfy: List[str] = field(default_factory=list)
    confidence: str = "low"
    actionable_now: bool = False
    opportunity_score: Optional[float] = None
    critic_verdict: Optional[str] = None
    decided_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    notice: str = NOT_A_FORECAST

    @property
    def rejected(self) -> bool:
        return self.decision == "REJECTED"


def make_decision(
    inputs: DecisionInputs,
    fusion: FusionResult,
    classification: SetupClassification,
    plan: Optional[TradeLevelPlan],
    opportunity: OpportunityEvaluation,
    critic: CriticReport,
    safety: SafetyReport,
) -> TradeDecision:
    """Classify the candidate. Transparent, and able to reject everything."""
    out = TradeDecision(symbol=inputs.symbol)
    out.opportunity_score = opportunity.score
    out.critic_verdict = critic.verdict
    out.confidence = opportunity.confidence
    setup = classification.primary

    # --- 1. Rejections. A specific unacceptable issue, not a low score. -----
    rejections: List[str] = []
    for finding in safety.blocking_findings:
        rejections.append(f"{finding.label}: {finding.detail}")
    for veto in fusion.rejecting_vetoes:
        rejections.append(f"{veto.headline}: {veto.detail}")
    if critic.verdict == "FAIL":
        for concern in critic.critical or critic.high:
            rejections.append(f"Critic: {concern.headline} - {concern.evidence}")
        if not critic.critical and not critic.high:
            rejections.append(f"Critic returned FAIL: {critic.counter_thesis}")
    if setup is not None and setup.dead:
        rejections.append(f"The setup is {setup.status}: {setup.status_meaning}")

    # An absence of data is not a rejection of the stock. Say "no trade -
    # insufficient evidence" rather than implying the candidate was examined
    # and found wanting.
    blocking_keys = {f.key for f in safety.blocking_findings}
    if blocking_keys and blocking_keys <= ABSENCE_KEYS and not fusion.rejecting_vetoes:
        out.decision = "NO_TRADE"
        out.primary_reasons = [
            f"{f.label}: {f.detail}" for f in safety.blocking_findings
        ]
        out.blocking_reasons = list(out.primary_reasons)
        out.rationale = (
            "NO TRADE - insufficient evidence. "
            + " ".join(out.primary_reasons[:2])
            + " Nothing was analysed, so this is not a judgement on the stock."
        )
        out.definition = DEFINITIONS[out.decision]
        return out

    if rejections:
        out.decision = "REJECTED"
        out.blocking_reasons = rejections
        out.primary_reasons = rejections[:3]
        out.actionable_now = False
        out.rationale = (
            f"Rejected on {len(rejections)} specific issue(s), not on a low score. "
            + " ".join(rejections[:2])
            + " The candidate is set aside rather than downgraded."
        )
        out.definition = DEFINITIONS[out.decision]
        return out

    # --- 2. Nothing to decide on -------------------------------------------
    if setup is None:
        out.decision = "NO_TRADE"
        out.primary_reasons = classification.reasons_none or [classification.conclusion]
        out.rationale = (
            f"{classification.conclusion} No setup means no defined invalidation level, and "
            f"without one there is no trade to plan."
        )
        out.definition = DEFINITIONS[out.decision]
        return out

    if fusion.score is None or fusion.coverage < MIN_EVIDENCE_COVERAGE:
        out.decision = "NO_TRADE"
        out.primary_reasons = (
            [f"Only {fusion.coverage * 100:.0f}% of the signal weighting could be read."]
            + fusion.missing[:3]
        )
        out.rationale = (
            f"Too little of the evidence base could be read "
            f"({fusion.coverage * 100:.0f}% of the signal weighting, against a "
            f"{MIN_EVIDENCE_COVERAGE * 100:.0f}% floor) to justify a trade. This is an "
            f"absence of evidence, not a verdict on the stock."
        )
        out.definition = DEFINITIONS[out.decision]
        return out

    # --- 3. The plan did not validate --------------------------------------
    if plan is None or not plan.available:
        reasons = list(plan.refused_because) if plan is not None else ["No plan was produced."]
        # A setup that is still developing is a watchlist item; a setup that is
        # live but whose levels fail validation is a rejection.
        if setup.developing:
            out.decision = "WATCHLIST"
            out.primary_reasons = [
                f"{setup.name} is {setup.status}: {setup.status_meaning}"
            ] + reasons[:2]
            out.conditions_to_satisfy = list(setup.confirmation_conditions)
            out.rationale = (
                f"{setup.name} is {setup.status}, so there is something worth following, but "
                f"no entry can be planned yet: {reasons[0] if reasons else 'levels did not validate'}"
            )
        else:
            out.decision = "REJECTED"
            out.blocking_reasons = reasons
            out.primary_reasons = reasons[:3]
            out.rationale = (
                f"{setup.name} is {setup.status} but no valid entry, stop and target exist: "
                + (reasons[0] if reasons else "the levels did not validate.")
            )
        out.definition = DEFINITIONS[out.decision]
        return out

    # --- 4. A valid plan exists. How confident can we be in taking it? -----
    rr = plan.risk_reward
    conditions = list(setup.confirmation_conditions) + list(plan.confirmation_conditions)
    out.conditions_to_satisfy = list(dict.fromkeys(conditions))

    if plan.waiting_preferred:
        out.decision = "WAIT_FOR_CONFIRMATION"
        out.primary_reasons = [plan.waiting_rationale] + out.conditions_to_satisfy[:2]
        out.rationale = (
            f"The plan validates - {rr.summary if rr else ''} - but "
            f"{plan.waiting_rationale[0].lower() + plan.waiting_rationale[1:]}"
        )
        out.actionable_now = False
        out.definition = DEFINITIONS[out.decision]
        return out

    score = opportunity.score or 0.0
    strong = (
        score >= STRONG_MIN_OPPORTUNITY
        and setup.status == "CONFIRMED"
        and setup.quality == "high"
        and critic.verdict == "PASS"
        and not fusion.conflicts
        and not fusion.vetoes
        and safety.actionable
        and bool(rr and rr.meets_threshold)
    )
    if strong:
        out.decision = "STRONG_CANDIDATE"
        out.actionable_now = True
        out.primary_reasons = [
            f"{setup.name} is CONFIRMED with high quality.",
            f"Opportunity {score:.1f}/100 ({opportunity.band}).",
            f"Risk/reward {rr.risk_reward:.2f}:1 against a {rr.threshold:.1f}:1 threshold.",
            "The critic found no material objection.",
        ]
        out.rationale = (
            f"Every condition for the strongest classification is met: a confirmed "
            f"high-quality setup, a validated plan at {rr.risk_reward:.2f}:1, no signal "
            f"conflict, no veto, no blocking data issue and a critic PASS."
        )
    elif score >= CANDIDATE_MIN_OPPORTUNITY and rr and rr.meets_threshold:
        out.decision = "CANDIDATE"
        out.actionable_now = True
        out.primary_reasons = [
            f"{setup.name} is {setup.status} with {setup.quality} quality.",
            f"Opportunity {score:.1f}/100 ({opportunity.band}).",
            f"Risk/reward {rr.risk_reward:.2f}:1 against a {rr.threshold:.1f}:1 threshold.",
        ]
        uncertainty: List[str] = []
        if critic.verdict == "CAUTION":
            uncertainty.append(f"the critic raised {len(critic.concerns)} concern(s)")
        if fusion.conflicts:
            uncertainty.append(f"{len(fusion.conflicts)} signal conflict(s)")
        if fusion.vetoes:
            uncertainty.append(f"{len(fusion.vetoes)} veto rule(s) fired")
        if setup.status != "CONFIRMED":
            uncertainty.append(f"the setup is {setup.status} rather than CONFIRMED")
        if safety.warnings:
            uncertainty.append(f"{len(safety.warnings)} data caveat(s)")
        out.primary_reasons.extend(uncertainty)
        out.rationale = (
            f"The plan validates and the evidence supports considering it, but it falls short "
            f"of the strongest classification"
            + (": " + ", ".join(uncertainty) + "." if uncertainty else ".")
        )
    else:
        out.decision = "NO_TRADE"
        out.actionable_now = False
        reasons = []
        if score < CANDIDATE_MIN_OPPORTUNITY:
            reasons.append(
                f"Opportunity {score:.1f}/100 is below the {CANDIDATE_MIN_OPPORTUNITY:.0f} "
                f"floor for a candidate."
            )
        if rr and not rr.meets_threshold:
            reasons.append(
                f"Risk/reward {rr.risk_reward:.2f}:1 is below the {rr.threshold:.1f}:1 threshold."
            )
        out.primary_reasons = reasons
        out.rationale = (
            "A plan exists but the evidence does not justify taking it: " + " ".join(reasons)
            + " Not every chart that can be planned deserves to be traded."
        )

    out.definition = DEFINITIONS[out.decision]
    return out
