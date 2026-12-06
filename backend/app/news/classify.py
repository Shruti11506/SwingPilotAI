"""News categorisation (Phase 5, step 4).

Deterministic, because classification must be reproducible and auditable: the
same headline always lands in the same category, and the matched phrases are
returned so the decision can be checked rather than trusted.

This is pattern matching with weights and priorities, not a bag-of-words vote.
Three things make it more than keyword spotting:

  * Phrases beat single words. "stake sale" is promoter activity; "sale" alone
    is nothing.
  * Categories have priority. A headline about an earnings-driven stock move is
    earnings news, not "macro", even though it may contain the word "market".
  * The runner-up is reported. When two categories score close together the item
    is marked low confidence instead of being presented as a clean fit.

Sentiment and impact are deliberately NOT decided here - see analyze.py. The
brief's instruction that keyword sentiment must not be the final analysis is
the reason the two steps are separate modules.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

Category = str

CATEGORIES: Tuple[Category, ...] = (
    "earnings",
    "revenue_profit",
    "orders_contracts",
    "expansion",
    "ma",
    "fundraising",
    "debt",
    "management",
    "promoter",
    "regulatory",
    "legal",
    "governance",
    "product",
    "sector",
    "macro",
    "other",
)

CATEGORY_LABELS: Dict[Category, str] = {
    "earnings": "Earnings / results",
    "revenue_profit": "Revenue / profit update",
    "orders_contracts": "Orders / contracts",
    "expansion": "Expansion",
    "ma": "Acquisitions / mergers",
    "fundraising": "Fundraising",
    "debt": "Debt",
    "management": "Management change",
    "promoter": "Promoter activity",
    "regulatory": "Regulatory action",
    "legal": "Legal issue",
    "governance": "Governance issue",
    "product": "Product launch",
    "sector": "Sector news",
    "macro": "Macroeconomic development",
    "other": "Other",
}

#: Higher wins a near-tie. Company-specific, financially material categories
#: outrank the broad ones, so a specific event is never buried under "sector".
PRIORITY: Dict[Category, int] = {
    "earnings": 10, "governance": 10, "regulatory": 9, "legal": 9, "ma": 9,
    "promoter": 8, "orders_contracts": 8, "fundraising": 8, "debt": 8,
    "revenue_profit": 7, "management": 7, "expansion": 6, "product": 5,
    "sector": 3, "macro": 2, "other": 0,
}

#: category -> ((phrase, weight), ...). Phrases are matched on a normalised,
#: space-padded string, so "q2" matches the token and not "q20".
PATTERNS: Dict[Category, Tuple[Tuple[str, float], ...]] = {
    "earnings": (
        ("q1 results", 6), ("q2 results", 6), ("q3 results", 6), ("q4 results", 6),
        ("quarterly results", 6), ("quarterly earnings", 6), ("annual results", 5),
        ("earnings call", 4), ("results announcement", 5), ("board meeting to consider results", 5),
        ("reports q", 5), ("posts q", 5), ("q1 fy", 3), ("q2 fy", 3), ("q3 fy", 3), ("q4 fy", 3),
        ("earnings", 3), ("results", 2), ("eps", 2), ("beats estimates", 4), ("misses estimates", 4),
        ("profit after tax", 3), ("pat", 1.5),
    ),
    "revenue_profit": (
        ("net profit", 5), ("revenue growth", 5), ("revenue rises", 5), ("revenue falls", 5),
        ("profit rises", 5), ("profit falls", 5), ("profit jumps", 5), ("profit declines", 5),
        ("profit surges", 5), ("profit drops", 5), ("margin expansion", 4), ("margin contraction", 4),
        ("sales growth", 4), ("topline", 3), ("bottomline", 3), ("ebitda", 3), ("revenue", 2),
        ("turnover", 2), ("margins", 2),
    ),
    "orders_contracts": (
        ("order win", 6), ("wins order", 6), ("bags order", 6), ("secures order", 6),
        ("new order", 5), ("order book", 5), ("contract win", 6), ("wins contract", 6),
        ("bags contract", 6), ("awarded contract", 6), ("letter of award", 6), ("loa", 2),
        ("work order", 5), ("tender", 3), ("mandate", 3), ("deal win", 4), ("order inflow", 5),
        ("order from", 5), ("highway contract", 5), ("export contract", 5),
        ("supply contract", 5), ("epc contract", 5), ("order worth", 5), ("contract worth", 5),
        ("order", 3), ("contract", 3),
    ),
    "expansion": (
        ("new plant", 6), ("capacity expansion", 6), ("expands capacity", 6), ("greenfield", 5),
        ("brownfield", 5), ("new facility", 5), ("capex plan", 5), ("sets up", 3),
        ("to invest", 4), ("expansion", 3), ("new store", 4), ("enters market", 4),
        ("foray", 4), ("commissions", 3),
    ),
    "ma": (
        ("acquires", 6), ("acquisition of", 6), ("to acquire", 6), ("merger", 6),
        ("merges with", 6), ("amalgamation", 5), ("demerger", 5), ("takeover", 5),
        ("buys stake in", 5), ("acquires stake", 5), ("open offer", 5), ("slump sale", 4),
        ("divests", 5), ("divestment", 5), ("sells unit", 5), ("sells business", 5),
        ("acquisition", 4), ("joint venture", 4),
    ),
    "fundraising": (
        ("qip", 6), ("qualified institutional placement", 6), ("rights issue", 6),
        ("preferential allotment", 6), ("fund raise", 5), ("fundraising", 5),
        ("raises funds", 5), ("to raise", 4), ("ipo", 4), ("fpo", 4), ("issue of shares", 4),
        ("share allotment", 4), ("warrants", 3), ("placement", 3), ("equity dilution", 5),
        ("bonus issue", 5), ("stock split", 5), ("buyback", 5), ("dividend", 3),
    ),
    "debt": (
        ("raises debt", 6), ("debt reduction", 6), ("repays debt", 6), ("prepays", 5),
        ("debt free", 6), ("ncd", 4), ("non convertible debenture", 5), ("bond issue", 5),
        ("credit rating", 5), ("rating upgrade", 6), ("rating downgrade", 6), ("default", 6),
        ("loan", 3), ("borrowing", 4), ("refinanc", 5), ("debt", 2), ("interest cost", 3),
        ("insolvency", 6), ("nclt", 5), ("ibc", 3),
    ),
    "management": (
        ("appoints", 5), ("steps down", 6), ("resigns", 6), ("resignation", 6),
        ("new ceo", 6), ("new cfo", 6), ("new md", 5), ("managing director", 4),
        ("chief executive", 4), ("chief financial officer", 4), ("board appoints", 5),
        ("elevated to", 4), ("succession", 4), ("tenure", 3), ("reappointment", 4),
    ),
    "promoter": (
        ("promoter stake", 6), ("promoter holding", 6), ("promoter pledge", 6),
        ("pledged shares", 6), ("stake sale", 5), ("promoter sells", 6), ("promoter buys", 6),
        ("insider trading", 5), ("block deal", 4), ("bulk deal", 4), ("open market purchase", 4),
        ("promoter", 3), ("pledge", 4),
    ),
    "regulatory": (
        ("sebi", 6), ("rbi", 5), ("cci approval", 6), ("competition commission", 5),
        ("show cause notice", 6), ("regulatory approval", 5), ("licence", 4), ("license", 4),
        ("approval from", 4), ("gst notice", 5), ("tax demand", 6), ("income tax notice", 6),
        ("penalty", 5), ("fine", 4), ("ban", 5), ("suspends", 5), ("compliance", 3),
        ("usfda", 6), ("fda", 4), ("import alert", 6), ("warning letter", 6),
        ("inspection", 4), ("clearance", 4), ("regulator", 4),
    ),
    "legal": (
        ("lawsuit", 6), ("court", 5), ("tribunal", 5), ("litigation", 6), ("arbitration", 5),
        ("verdict", 5), ("appeal", 4), ("sues", 6), ("legal notice", 5), ("fir", 3),
        ("supreme court", 5), ("high court", 5), ("judgment", 4), ("settlement", 4),
    ),
    "governance": (
        ("auditor resigns", 7), ("auditor resignation", 7), ("qualified opinion", 6),
        ("accounting irregularit", 7), ("fraud", 7), ("misstatement", 6), ("whistleblower", 6),
        ("forensic audit", 7), ("resignation of auditor", 7), ("corporate governance", 5),
        ("related party", 5), ("siphon", 6), ("embezzl", 7), ("raid", 5), ("ed summons", 6),
        ("enforcement directorate", 6), ("cbi", 5),
    ),
    "product": (
        ("launches", 5), ("launch of", 5), ("unveils", 5), ("new product", 5),
        ("introduces", 4), ("rolls out", 4), ("patent", 4), ("approval for drug", 5),
        ("anda", 4), ("new model", 4), ("partnership with", 3), ("tie up", 3), ("collaborat", 3),
    ),
    "sector": (
        ("sector outlook", 5), ("industry growth", 5), ("peers", 3), ("sector", 3),
        ("industry", 3), ("auto sales", 4), ("steel prices", 4), ("cement prices", 4),
        ("crude oil", 3), ("commodity prices", 4), ("demand outlook", 4), ("export", 2),
    ),
    "macro": (
        ("inflation", 5), ("repo rate", 6), ("monetary policy", 6), ("gdp", 5),
        ("union budget", 6), ("fiscal deficit", 5), ("rupee", 4), ("fii", 4), ("dii", 4),
        ("nifty", 3), ("sensex", 3), ("us fed", 5), ("federal reserve", 5), ("tariff", 4),
        ("interest rates", 4), ("economy", 3),
    ),
}


@dataclass
class Classification:
    category: Category
    label: str
    confidence: str = "medium"
    score: float = 0.0
    runner_up: Optional[Category] = None
    runner_up_score: float = 0.0
    #: The phrases that produced the decision, so it can be audited.
    matched: List[str] = field(default_factory=list)
    detail: str = ""


def _normalise(text: str) -> str:
    cleaned = "".join(ch.lower() if (ch.isalnum() or ch.isspace()) else " " for ch in text)
    return f" {' '.join(cleaned.split())} "


def score_categories(text: str) -> Dict[Category, Tuple[float, List[str]]]:
    """Every category's score with the phrases that earned it."""
    haystack = _normalise(text)
    out: Dict[Category, Tuple[float, List[str]]] = {}
    for category, patterns in PATTERNS.items():
        total = 0.0
        matched: List[str] = []
        for phrase, weight in patterns:
            if f" {phrase}" in haystack or phrase in haystack:
                total += weight
                matched.append(phrase)
        if total:
            out[category] = (total, matched)
    return out


def classify(text: str) -> Classification:
    """Pick one category, or 'other' when nothing matches well enough."""
    scores = score_categories(text)
    if not scores:
        return Classification(
            category="other", label=CATEGORY_LABELS["other"], confidence="low",
            detail="No category phrase matched, so this is uncategorised rather than forced into a bucket.",
        )

    ordered = sorted(
        scores.items(), key=lambda kv: (kv[1][0], PRIORITY.get(kv[0], 0)), reverse=True
    )
    top_category, (top_score, top_matched) = ordered[0]

    # A near-tie is resolved by priority, not by whichever sorted first.
    if len(ordered) > 1:
        second_category, (second_score, _) = ordered[1]
        if second_score >= top_score * 0.85 and PRIORITY.get(second_category, 0) > PRIORITY.get(top_category, 0):
            top_category, top_score, top_matched = (
                second_category, second_score, scores[second_category][1]
            )
            ordered = [ordered[1], ordered[0]] + ordered[2:]
        second_category, second_score = ordered[1][0], ordered[1][1][0]
    else:
        second_category, second_score = None, 0.0

    margin = top_score - second_score
    if top_score >= 6 and margin >= 3:
        confidence = "high"
    elif top_score >= 4:
        confidence = "medium"
    else:
        confidence = "low"

    detail = (
        f"Matched {', '.join(sorted(top_matched)[:5])} (score {top_score:.1f})."
        + (
            f" Closest alternative was {CATEGORY_LABELS.get(second_category, second_category)} "
            f"at {second_score:.1f}, so confidence is {confidence}."
            if second_category and margin < 3
            else ""
        )
    )
    return Classification(
        category=top_category, label=CATEGORY_LABELS[top_category], confidence=confidence,
        score=round(top_score, 1), runner_up=second_category,
        runner_up_score=round(second_score, 1), matched=sorted(set(top_matched)), detail=detail,
    )


def classify_many(texts: Sequence[str]) -> List[Classification]:
    return [classify(t) for t in texts]
