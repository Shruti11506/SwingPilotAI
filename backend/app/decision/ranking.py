"""Multi-stock comparison and ranking (section 13).

Candidates are ranked on the dimensions a trade decision actually turns on -
decision class first, then evidence, then setup, risk/reward, market alignment
and budget feasibility - and the comparison explains why one ranks above
another in those terms.

Explicitly not a sort by technical score: a stock with the best chart in the
list can rank last here because its plan was refused, its sector is lagging or
it cannot be bought within the stated budget. The engine is also allowed to
rank nobody: if every candidate is weak the answer is NO TRADE.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

#: Decision classes in descending order of how tradable they are.
_DECISION_RANK = {
    "STRONG_CANDIDATE": 5,
    "CANDIDATE": 4,
    "WAIT_FOR_CONFIRMATION": 3,
    "WATCHLIST": 2,
    "NO_TRADE": 1,
    "REJECTED": 0,
}
_CRITIC_RANK = {"PASS": 2, "CAUTION": 1, "FAIL": 0}
#: Only these decision classes can be put forward as a pick.
RECOMMENDABLE = ("STRONG_CANDIDATE", "CANDIDATE")


@dataclass
class RankedCandidate:
    symbol: str
    name: Optional[str] = None
    rank: Optional[int] = None
    decision: str = "NO_TRADE"
    opportunity_score: Optional[float] = None
    fused_signal: Optional[float] = None
    setup: Optional[str] = None
    setup_status: Optional[str] = None
    setup_quality: Optional[str] = None
    risk_reward: Optional[float] = None
    critic_verdict: Optional[str] = None
    market_regime: Optional[str] = None
    sector_rotation: Optional[str] = None
    affordable: Optional[bool] = None
    shares_affordable: Optional[int] = None
    capital_required: Optional[float] = None
    conflicts: List[str] = field(default_factory=list)
    blocking_reasons: List[str] = field(default_factory=list)
    why: str = ""
    error: Optional[str] = None

    @property
    def sort_key(self) -> tuple:
        """Decision class first. A refused plan cannot outrank a working one."""
        return (
            _DECISION_RANK.get(self.decision, 0),
            _CRITIC_RANK.get(self.critic_verdict or "FAIL", 0),
            self.opportunity_score if self.opportunity_score is not None else -1.0,
            self.risk_reward if self.risk_reward is not None else -1.0,
            1 if self.affordable else 0,
        )


@dataclass
class CandidateComparison:
    symbols: List[str] = field(default_factory=list)
    candidates: List[RankedCandidate] = field(default_factory=list)
    recommendation: Optional[str] = None
    recommendation_reason: str = ""
    runner_up: Optional[str] = None
    no_trade: bool = False
    rows: List[Dict[str, object]] = field(default_factory=list)
    errors: Dict[str, str] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    disclaimer: str = (
        "A comparison of retrieved evidence, not a recommendation to buy anything. A "
        "candidate ranking first is the best evidenced of those compared, which is not the "
        "same as being a good trade."
    )

    @property
    def ranked(self) -> List[RankedCandidate]:
        return [c for c in self.candidates if c.error is None]


#: The comparison rows, so the frontend and the API agree on what is compared.
COMPARISON_ROWS = (
    ("decision", "Decision", False),
    ("opportunity_score", "Opportunity score", True),
    ("fused_signal", "Weight of evidence", True),
    ("setup_status", "Setup status", False),
    ("setup_quality", "Setup quality", False),
    ("risk_reward", "Risk/reward", True),
    ("critic_verdict", "Critic verdict", False),
    ("sector_rotation", "Sector", False),
    ("shares_affordable", "Shares within budget", True),
)


def _explain(candidate: RankedCandidate, better_than: Optional[RankedCandidate]) -> str:
    """Why this candidate sits where it does, in comparison terms."""
    parts: List[str] = [f"{candidate.decision}."]
    if candidate.error:
        return f"Could not be evaluated: {candidate.error}"
    if candidate.setup:
        parts.append(
            f"{candidate.setup} ({candidate.setup_status}, {candidate.setup_quality} quality)."
        )
    if candidate.opportunity_score is not None:
        parts.append(f"Opportunity {candidate.opportunity_score:.1f}/100.")
    if candidate.risk_reward is not None:
        parts.append(f"Risk/reward {candidate.risk_reward:.2f}:1.")
    if candidate.critic_verdict:
        parts.append(f"Critic {candidate.critic_verdict}.")
    if candidate.blocking_reasons:
        parts.append(f"Blocked by: {candidate.blocking_reasons[0]}")
    if candidate.conflicts:
        parts.append(f"Conflicting signals: {'; '.join(candidate.conflicts[:2])}.")
    if candidate.affordable is False:
        parts.append("Not affordable within the stated budget.")

    if better_than is not None:
        differences: List[str] = []
        if _DECISION_RANK.get(candidate.decision, 0) > _DECISION_RANK.get(better_than.decision, 0):
            differences.append(
                f"a stronger decision class than {better_than.symbol} ({better_than.decision})"
            )
        if (
            candidate.opportunity_score is not None
            and better_than.opportunity_score is not None
            and candidate.opportunity_score > better_than.opportunity_score
        ):
            differences.append(
                f"{candidate.opportunity_score - better_than.opportunity_score:.1f} points more "
                f"opportunity evidence than {better_than.symbol}"
            )
        if (
            candidate.risk_reward is not None
            and better_than.risk_reward is not None
            and candidate.risk_reward > better_than.risk_reward
        ):
            differences.append(
                f"a better ratio than {better_than.symbol} "
                f"({candidate.risk_reward:.2f}:1 against {better_than.risk_reward:.2f}:1)"
            )
        if differences:
            parts.append("Ranks above " + better_than.symbol + " on " + ", ".join(differences) + ".")
    return " ".join(parts)


def compare_candidates(candidates: List[RankedCandidate]) -> CandidateComparison:
    """Rank already-evaluated candidates. Pure arithmetic and ordering."""
    out = CandidateComparison(symbols=[c.symbol for c in candidates])
    for candidate in candidates:
        if candidate.error:
            out.errors[candidate.symbol] = candidate.error

    usable = [c for c in candidates if c.error is None]
    out.candidates = sorted(usable, key=lambda c: c.sort_key, reverse=True) + [
        c for c in candidates if c.error is not None
    ]
    for index, candidate in enumerate(out.ranked, start=1):
        candidate.rank = index

    ranked = out.ranked
    for index, candidate in enumerate(ranked):
        candidate.why = _explain(candidate, ranked[index + 1] if index + 1 < len(ranked) else None)

    out.rows = [
        {
            "key": key,
            "label": label,
            "higher_is_better": higher,
            "values": {c.symbol: getattr(c, key, None) for c in ranked},
        }
        for key, label, higher in COMPARISON_ROWS
    ]

    recommendable = [c for c in ranked if c.decision in RECOMMENDABLE]
    if not recommendable:
        out.no_trade = True
        out.recommendation = None
        out.recommendation_reason = (
            "NO TRADE. None of the "
            f"{len(ranked)} candidate(s) compared reached CANDIDATE or STRONG_CANDIDATE: "
            + "; ".join(f"{c.symbol} is {c.decision}" for c in ranked[:4])
            + ". Returning no pick is a valid answer and is preferable to promoting the "
              "least bad candidate."
        )
        return out

    best = recommendable[0]
    out.recommendation = best.symbol
    if len(recommendable) > 1:
        out.runner_up = recommendable[1].symbol
    out.recommendation_reason = (
        f"{best.symbol} ranks first of {len(ranked)} compared. {best.why}"
        + (
            f" {out.runner_up} is the runner-up."
            if out.runner_up else
            " No other candidate reached a recommendable classification."
        )
    )
    if len(recommendable) < len(ranked):
        out.notes.append(
            f"{len(ranked) - len(recommendable)} of {len(ranked)} candidate(s) were not "
            f"recommendable and are listed with their reasons."
        )
    return out
