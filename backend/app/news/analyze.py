"""Contextual news analysis (Phase 5, step 4).

The brief is explicit that keyword sentiment must not be the final analysis, and
gives the worked example: a large order should be judged on its value relative
to company size, its execution period, its revenue contribution, and whether the
market has already reacted. That example is implemented literally here.

What makes this contextual rather than a polarity lookup:

  * Amounts are parsed out of the headline in Indian notation (crore, lakh,
    lakh crore) as well as million/billion, and measured against the company's
    own revenue and market capitalisation.
  * An execution period is parsed when stated, so a 1,200 crore order over four
    years is annualised before being called material.
  * Direction is read per category. "Raises 500 crore of debt" and "repays 500
    crore of debt" share every keyword and have opposite meaning.
  * Negation is handled, so "does not expect a penalty" is not penalty news.
  * The price move since publication is measured where price history is
    supplied, because an article from four sessions ago that the stock has
    already moved 9% on is no longer a catalyst.
  * A foreign-currency amount is NOT converted. No FX rate is retrieved, and
    inventing one to compute a revenue share would be fabricating a figure, so
    materiality is declined with that reason.

Nothing here claims a price reaction will follow. Positive news does not
guarantee a positive move, and the explanation says so where it matters.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

from app.data.fundamentals_base import TIER_LABEL, TIER_RANK, NewsArticle
from app.news.classify import Classification, classify
from app.news.relevance import company_tokens, is_relevant

Sentiment = str  # POSITIVE | NEGATIVE | NEUTRAL | MIXED
Impact = str  # LOW | MEDIUM | HIGH
Horizon = str  # SHORT-TERM | MEDIUM-TERM | LONG-TERM

#: Multipliers for Indian and international magnitude words.
MAGNITUDES: Tuple[Tuple[str, float], ...] = (
    ("lakh crore", 1e12),
    ("trillion", 1e12),
    ("crore", 1e7),
    ("billion", 1e9),
    ("million", 1e6),
    ("lakh", 1e5),
    ("bn", 1e9),
    ("mn", 1e6),
    ("cr", 1e7),
)

INR_MARKS = ("rs", "inr", "₹", "rupee", "rupees")
USD_MARKS = ("$", "usd", "us$", "dollar", "dollars")

#: Revenue share at or above which an order or deal is treated as material.
MATERIAL_LOW, MATERIAL_MEDIUM, MATERIAL_HIGH = 2.0, 8.0, 20.0

#: Categories where a rupee figure in the headline is the SIZE OF A TRANSACTION
#: and can therefore be measured against the company. In an earnings headline
#: the same figure is the result itself - "net profit 210 crore" is not a deal
#: worth 5% of revenue - so materiality is declined for those rather than
#: computed into a misleading percentage.
TRANSACTION_CATEGORIES = {"orders_contracts", "ma", "fundraising", "debt", "expansion"}

#: A price move this large since publication means the market has responded.
REACTED_PCT = 3.0

BASE_IMPACT: Dict[str, Impact] = {
    "earnings": "HIGH", "governance": "HIGH", "regulatory": "MEDIUM", "legal": "MEDIUM",
    "ma": "HIGH", "promoter": "MEDIUM", "orders_contracts": "MEDIUM", "fundraising": "MEDIUM",
    "debt": "MEDIUM", "revenue_profit": "MEDIUM", "management": "MEDIUM", "expansion": "LOW",
    "product": "LOW", "sector": "LOW", "macro": "LOW", "other": "LOW",
}

HORIZON: Dict[str, Horizon] = {
    "earnings": "SHORT-TERM", "revenue_profit": "SHORT-TERM", "promoter": "SHORT-TERM",
    "regulatory": "SHORT-TERM", "legal": "MEDIUM-TERM", "governance": "MEDIUM-TERM",
    "orders_contracts": "MEDIUM-TERM", "fundraising": "MEDIUM-TERM", "debt": "MEDIUM-TERM",
    "management": "MEDIUM-TERM", "ma": "LONG-TERM", "expansion": "LONG-TERM",
    "product": "LONG-TERM", "sector": "MEDIUM-TERM", "macro": "MEDIUM-TERM",
    "other": "MEDIUM-TERM",
}

#: Direction cues, read inside a category rather than as global polarity.
POSITIVE_CUES: Tuple[Tuple[str, float], ...] = (
    ("wins", 2), ("bags", 2), ("secures", 2), ("awarded", 2), ("surges", 2), ("jumps", 2),
    ("rises", 1.5), ("gains", 1.5), ("record high", 2), ("record", 1), ("beats", 2),
    ("upgrade", 2), ("upgraded", 2), ("approval", 2), ("approved", 2), ("clearance", 1.5),
    ("expands", 1.5), ("strong", 1.5), ("robust", 1.5), ("debt free", 2.5), ("repays", 2),
    ("prepays", 2), ("reduction in debt", 2.5), ("turnaround", 2), ("buyback", 2),
    ("bonus issue", 1.5), ("dividend", 1), ("highest ever", 2), ("outperform", 1.5),
    ("doubles", 1.5), ("multi year high", 2), ("resolves", 1.5), ("in favour", 2),
    ("to invest", 1.5), ("new plant", 1.5), ("capacity expansion", 1.5), ("commissions", 1.5),
)

NEGATIVE_CUES: Tuple[Tuple[str, float], ...] = (
    ("falls", 1.5), ("drops", 1.5), ("declines", 1.5), ("slumps", 2), ("plunges", 2.5),
    ("tanks", 2.5), ("loss", 2), ("losses", 2), ("downgrade", 2), ("downgraded", 2),
    ("penalty", 2.5), ("fine", 1.5), ("ban", 2.5), ("banned", 2.5), ("show cause", 2.5),
    ("notice", 1.5), ("probe", 2.5), ("investigation", 2.5), ("fraud", 3), ("resigns", 2),
    ("resignation", 2), ("steps down", 1.5), ("default", 3), ("recall", 2.5),
    ("warning letter", 3), ("import alert", 3), ("halt", 2), ("suspends", 2), ("delay", 1.5),
    ("delayed", 1.5), ("misses", 2), ("miss", 1.5), ("cuts", 1.5), ("slashes", 2),
    ("weak", 1.5), ("sluggish", 1.5), ("pledge", 2), ("insolvency", 3), ("nclt", 2),
    ("writes off", 2), ("impairment", 2), ("shortfall", 2), ("lower than", 1.5),
    ("stake sale by promoter", 2), ("exits", 1.5), ("shuts", 2), ("layoff", 2),
)

#: Words that flip the cue that follows them.
NEGATORS = (
    "no ", "not ", "without ", "denies", "denied", "rules out", "withdraws", "withdrawn",
    # Present and past tense both appear in Indian headlines ("HC quashes demand"),
    # and only matching the past tense let "quashes penalty" read as a penalty.
    "quash", "quashes", "quashed", "set aside", "sets aside", "dismisses", "dismissed",
    "drops", "dropped", "revokes", "revoked", "stays", "stayed", "overturns", "overturned",
    "waives", "waived", "lifts", "lifted", "cleared of", "acquits", "acquitted",
)

#: Phrases that mean an adverse regulatory or legal action has been REMOVED.
#: Checked before the adverse list, because "quashes penalty" is relief, not a penalty.
RELIEF_MARKS = (
    " quash", " quashes", " quashed", " set aside", " sets aside", " dismisses",
    " dismissed", " drops", " dropped", " revokes", " revoked", " stays ", " stayed",
    " overturns", " overturned", " waives", " waived", " lifts", " lifted", " withdraws",
    " withdrawn", " acquits", " acquitted", " cleared of", " relief", " in favour",
    " no penalty", " no fine", " rules out",
)

#: Categories where one event carries both a benefit and a cost.
INHERENTLY_MIXED = {
    "expansion": (
        "committing capital to new capacity builds future revenue and spends cash now, so it "
        "is a growth signal and a cash-flow cost at the same time"
    ),
    "fundraising": (
        "raising equity brings cash in but dilutes existing shareholders, so the net "
        "effect depends on what the money is used for"
    ),
    "ma": (
        "an acquisition adds assets and adds integration and funding risk at the same time"
    ),
}


@dataclass
class ParsedAmount:
    text: str
    value: Optional[float] = None
    currency: str = "INR"
    convertible: bool = True
    reason: Optional[str] = None


@dataclass
class Materiality:
    amount: Optional[float] = None
    currency: str = "INR"
    revenue_share_pct: Optional[float] = None
    market_cap_share_pct: Optional[float] = None
    execution_years: Optional[float] = None
    annualised_revenue_share_pct: Optional[float] = None
    band: Optional[str] = None
    reason: Optional[str] = None
    detail: str = ""


@dataclass
class MarketReaction:
    measured: bool = False
    move_pct: Optional[float] = None
    sessions: Optional[int] = None
    already_reacted: Optional[bool] = None
    reason: Optional[str] = None
    detail: str = ""


@dataclass
class CompanyContext:
    """What the analyser needs to judge context. Any field may be absent."""

    symbol: str
    company_name: Optional[str] = None
    market_cap: Optional[float] = None
    annual_revenue: Optional[float] = None
    #: (day, close) oldest first - used only to measure the post-publication move.
    price_history: Sequence[Tuple[date, float]] = field(default_factory=tuple)
    sector: Optional[str] = None


@dataclass
class NewsAnalysis:
    article: NewsArticle
    classification: Classification
    sentiment: Sentiment = "NEUTRAL"
    impact: Impact = "LOW"
    horizon: Horizon = "MEDIUM-TERM"
    catalyst_or_risk: str = "neither"
    company_relevance: str = "unclear"
    confidence: str = "low"
    source_reliability: str = ""
    explanation: str = ""
    amounts: List[ParsedAmount] = field(default_factory=list)
    materiality: Materiality = field(default_factory=Materiality)
    market_reaction: MarketReaction = field(default_factory=MarketReaction)
    direction_cues: Dict[str, List[str]] = field(default_factory=dict)
    #: Set when the item is a duplicate of an earlier one (filled in by dedupe).
    duplicate_of: Optional[str] = None


# --------------------------------------------------------------------------- #
# Amount and duration parsing
# --------------------------------------------------------------------------- #
def _tokens(text: str) -> List[str]:
    cleaned = "".join(
        ch.lower() if (ch.isalnum() or ch.isspace() or ch in ".,$₹") else " " for ch in text
    )
    return cleaned.split()


def _as_number(token: str) -> Optional[float]:
    cleaned = token.replace(",", "").rstrip(".")
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_amounts(text: str) -> List[ParsedAmount]:
    """Money figures in a headline, in Indian and international notation."""
    tokens = _tokens(text)
    lowered = " ".join(tokens)
    out: List[ParsedAmount] = []

    for index, token in enumerate(tokens):
        number = _as_number(token.lstrip("₹$"))
        if number is None or number <= 0:
            continue
        window = " ".join(tokens[index + 1 : index + 4])
        multiplier: Optional[float] = None
        unit = ""
        for word, factor in MAGNITUDES:
            if window.startswith(word) or f" {word}" in f" {window}":
                multiplier, unit = factor, word
                break
        if multiplier is None:
            continue

        before = " ".join(tokens[max(0, index - 3) : index + 1])
        currency = "INR"
        convertible = True
        reason = None
        if any(mark in before for mark in USD_MARKS) or token.startswith("$"):
            currency = "USD"
            convertible = False
            reason = (
                "the figure is in US dollars and no exchange rate is retrieved; converting "
                "it with an assumed rate would be inventing a number"
            )
        elif not any(mark in before for mark in INR_MARKS) and "₹" not in text:
            # Indian magnitude words imply rupees; neutral words do not.
            if unit in ("crore", "lakh", "lakh crore", "cr"):
                currency = "INR"
            else:
                currency = "UNKNOWN"
                convertible = False
                reason = "no currency is stated beside the figure, so it cannot be compared to rupee revenue"

        out.append(
            ParsedAmount(
                text=f"{token} {unit}".strip(),
                value=number * multiplier if convertible else None,
                currency=currency, convertible=convertible, reason=reason,
            )
        )
    return out


def parse_execution_years(text: str) -> Optional[float]:
    """'over three years', 'in 24 months', 'by FY28' -> years, when stated."""
    tokens = _tokens(text)
    words = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
        "eight": 8, "nine": 9, "ten": 10,
    }
    for index, token in enumerate(tokens):
        if token not in ("year", "years", "month", "months"):
            continue
        previous = tokens[index - 1] if index else ""
        number = _as_number(previous)
        if number is None:
            number = words.get(previous)
        if number is None:
            continue
        return float(number) / 12.0 if token.startswith("month") else float(number)
    return None


# --------------------------------------------------------------------------- #
# The pieces of the judgement
# --------------------------------------------------------------------------- #
def mentions(haystack: str, phrase: str) -> bool:
    """Phrase present and NOT negated. The category readings below use this, so
    'rules out penalty' is not read as penalty news just because the branch for
    regulatory events looked for the word."""
    position = haystack.find(phrase if phrase.startswith(" ") else f" {phrase}")
    if position < 0:
        position = haystack.find(phrase)
        if position < 0:
            return False
    preceding = haystack[max(0, position - 18) : position + 1]
    return not any(negator in preceding for negator in NEGATORS)


def _cue_hits(text: str, cues: Sequence[Tuple[str, float]]) -> Tuple[float, List[str]]:
    haystack = f" {' '.join(_tokens(text))} "
    total = 0.0
    hits: List[str] = []
    for phrase, weight in cues:
        position = haystack.find(f" {phrase}")
        if position < 0:
            continue
        preceding = haystack[max(0, position - 18) : position + 1]
        if any(negator in preceding for negator in NEGATORS):
            continue  # negated: "rules out penalty" is not penalty news
        total += weight
        hits.append(phrase)
    return total, hits


def assess_materiality(
    amounts: Sequence[ParsedAmount],
    context: CompanyContext,
    execution_years: Optional[float],
    category: Optional[str] = None,
) -> Materiality:
    """An order's size only means something next to the company's own scale."""
    if category is not None and category not in TRANSACTION_CATEGORIES:
        return Materiality(
            reason=(
                f"a rupee figure in a {category.replace('_', ' ')} headline is the reported "
                f"result, not the size of a transaction, so measuring it against revenue "
                f"would be misleading"
            ),
            detail="Materiality not applicable to this category.",
        )
    usable = [a for a in amounts if a.convertible and a.value is not None and a.currency == "INR"]
    if not usable:
        blocked = next((a for a in amounts if not a.convertible), None)
        return Materiality(
            reason=(
                blocked.reason
                if blocked is not None
                else "no monetary figure was stated in the headline or summary"
            ),
            detail="Size could not be measured against the company, so impact rests on the event type alone.",
        )

    largest = max(usable, key=lambda a: a.value or 0.0)
    out = Materiality(amount=largest.value, currency="INR", execution_years=execution_years)

    if context.annual_revenue and context.annual_revenue > 0 and out.amount:
        out.revenue_share_pct = round(out.amount / context.annual_revenue * 100.0, 2)
        if execution_years and execution_years > 0:
            out.annualised_revenue_share_pct = round(out.revenue_share_pct / execution_years, 2)
    if context.market_cap and context.market_cap > 0 and out.amount:
        out.market_cap_share_pct = round(out.amount / context.market_cap * 100.0, 2)

    basis = out.annualised_revenue_share_pct if out.annualised_revenue_share_pct is not None else out.revenue_share_pct
    if basis is None:
        out.reason = (
            "the company's annual revenue was not retrieved, so the figure cannot be put in "
            "proportion"
        )
        out.detail = f"Stated figure {largest.text}; scale unknown."
        return out

    out.band = "HIGH" if basis >= MATERIAL_HIGH else ("MEDIUM" if basis >= MATERIAL_MEDIUM else ("LOW" if basis >= MATERIAL_LOW else "IMMATERIAL"))
    parts = [f"Stated figure {largest.text} ({out.amount:,.0f})"]
    if out.revenue_share_pct is not None:
        parts.append(f"{out.revenue_share_pct:.1f}% of annual revenue")
    if execution_years:
        parts.append(
            f"stated over {execution_years:.1f} year(s), so {out.annualised_revenue_share_pct:.1f}% a year"
        )
    else:
        parts.append("no execution period stated, so this is not annualised and may be spread over several years")
    if out.market_cap_share_pct is not None:
        parts.append(f"{out.market_cap_share_pct:.1f}% of market capitalisation")
    parts.append(f"materiality {out.band}")
    out.detail = "; ".join(parts) + "."
    return out


def measure_reaction(article: NewsArticle, context: CompanyContext) -> MarketReaction:
    """Has the market already moved on this? Measured, not assumed."""
    out = MarketReaction()
    if article.published_at is None:
        out.reason = "the article has no publication timestamp, so no window can be measured"
        return out
    if not context.price_history:
        out.reason = "no price history was supplied to this call"
        return out

    published_day = article.published_at.date()
    history = sorted(context.price_history)
    before = [(d, c) for d, c in history if d <= published_day]
    after = [(d, c) for d, c in history if d > published_day]
    if not before:
        out.reason = f"price history starts after {published_day.isoformat()}"
        return out
    if not after:
        out.reason = (
            f"no trading session has closed since {published_day.isoformat()}, so the market "
            f"has not had a chance to respond"
        )
        return out

    base = before[-1][1]
    latest = after[-1][1]
    if base <= 0:
        out.reason = "the reference close is not usable"
        return out

    out.measured = True
    out.move_pct = round((latest - base) / base * 100.0, 2)
    out.sessions = len(after)
    out.already_reacted = abs(out.move_pct) >= REACTED_PCT
    out.detail = (
        f"The stock has moved {out.move_pct:+.2f}% over the {out.sessions} session(s) since "
        f"publication. "
        + (
            "A move of that size suggests the market has already responded, so this is less "
            "likely to be an unpriced catalyst."
            if out.already_reacted
            else "That is within normal noise, so the information may not yet be reflected in "
            "the price - or the market may simply not consider it material."
        )
    )
    return out


def assess_relevance(article: NewsArticle, context: CompanyContext) -> Tuple[str, str]:
    """Is the company the subject, or merely mentioned?"""
    tokens = company_tokens(context.symbol, context.company_name)
    bare = context.symbol.split(".")[0].upper()
    tickers = [t.upper() for t in article.tickers]
    in_title = is_relevant(article.title, tokens)
    in_body = is_relevant(article.text, tokens)
    single_ticker = len(tickers) == 1 and any(bare in t for t in tickers)

    if in_title and (single_ticker or not tickers):
        return "primary subject", "the company is named in the headline"
    if in_title:
        return (
            "primary subject",
            f"the company is named in the headline; the item is also tagged to "
            f"{len(tickers)} ticker(s)",
        )
    if any(bare in t for t in tickers) and len(tickers) > 3:
        return (
            "mentioned among many",
            f"the company is one of {len(tickers)} tagged tickers and is not in the headline, "
            f"so this is likely market-wide coverage",
        )
    if in_body:
        return "mentioned in passing", "the company appears in the summary but not the headline"
    return (
        "unclear",
        "the company is not named in the headline or summary; it was returned by the "
        "provider as related",
    )


def _sentiment(
    category: str, text: str
) -> Tuple[Sentiment, Dict[str, List[str]], str]:
    """Direction, read inside the category. Debt raised and debt repaid differ."""
    positive_score, positive_hits = _cue_hits(text, POSITIVE_CUES)
    negative_score, negative_hits = _cue_hits(text, NEGATIVE_CUES)
    cues = {"positive": positive_hits, "negative": negative_hits}
    haystack = f" {' '.join(_tokens(text))} "

    # Category-specific readings that pure polarity gets wrong.
    if category == "debt":
        if any(mentions(haystack, k) for k in (" repays", " prepays", " debt free", " reduction in debt", " rating upgrade")):
            return "POSITIVE", cues, "debt being reduced or re-rated upward lowers fixed obligations"
        if any(mentions(haystack, k) for k in (" raises debt", " borrowing", " ncd ", " bond issue", " rating downgrade", " default", " insolvency")):
            return "NEGATIVE", cues, "new borrowing or a downgrade raises the cost and risk of the balance sheet"
    if category == "promoter":
        if mentions(haystack, " promoter buys") or mentions(haystack, " open market purchase"):
            return "POSITIVE", cues, "promoters adding to their holding is usually read as confidence"
        if any(mentions(haystack, k) for k in (" promoter sells", " stake sale", " pledge", " pledged shares")):
            return "NEGATIVE", cues, "promoter selling or pledging is usually read as the opposite"
    if category == "governance":
        return (
            "NEGATIVE", cues,
            "governance events are treated as negative by default; they bear on the reliability "
            "of every other number in the file",
        )
    if category in ("regulatory", "legal"):
        # Relief first. An order being quashed, set aside or withdrawn is the
        # opposite of the order itself, and matching the adverse word alone
        # reports a win against the regulator as a loss.
        if any(mentions(haystack, k) for k in RELIEF_MARKS):
            return (
                "POSITIVE", cues,
                "the adverse order appears to have been quashed, withdrawn or set aside, "
                "which removes the cost rather than imposing it",
            )
        if any(mentions(haystack, k) for k in (" approval", " approved", " clearance", " licence", " license")):
            return "POSITIVE", cues, "a regulatory approval removes an obstacle"
        if any(
            mentions(haystack, k)
            for k in (
                " show cause", " penalty", " ban", " warning letter", " import alert",
                " tax demand", " prosecution", " summons", " contempt",
            )
        ):
            return "NEGATIVE", cues, "regulatory or legal action carries cost and operational restriction"
    if category == "orders_contracts" and positive_score >= negative_score:
        return "POSITIVE", cues, "an order or contract win adds to the order book"

    if category in INHERENTLY_MIXED and positive_score and not negative_score:
        return "MIXED", cues, INHERENTLY_MIXED[category]

    if positive_score and negative_score:
        if abs(positive_score - negative_score) <= 1.0:
            return "MIXED", cues, "the item carries cues in both directions of similar weight"
        return (
            ("POSITIVE" if positive_score > negative_score else "NEGATIVE"),
            cues,
            "cues point both ways but one side is clearly stronger",
        )
    if positive_score:
        return "POSITIVE", cues, "only positive direction cues were found"
    if negative_score:
        return "NEGATIVE", cues, "only negative direction cues were found"
    return (
        "NEUTRAL", cues,
        "no directional cue was found, so the item is reported as neutral rather than guessed",
    )


def _impact(
    category: str, materiality: Materiality, reaction: MarketReaction, tier: str, relevance: str
) -> Tuple[Impact, List[str]]:
    """Start from the event type, then move on measured context."""
    order = ["LOW", "MEDIUM", "HIGH"]
    level = order.index(BASE_IMPACT.get(category, "LOW"))
    notes = [f"base impact for {category} is {order[level]}"]

    if materiality.band == "HIGH":
        level = 2
        notes.append("the stated figure is large relative to revenue")
    elif materiality.band == "MEDIUM":
        level = max(level, 1)
        notes.append("the stated figure is moderate relative to revenue")
    elif materiality.band == "IMMATERIAL":
        level = max(0, level - 1)
        notes.append("the stated figure is small relative to revenue, so impact is reduced")

    if relevance in ("mentioned in passing", "mentioned among many", "unclear"):
        level = max(0, level - 1)
        notes.append("the company is not the subject of the article, so impact is reduced")

    if TIER_RANK.get(tier, 1) <= 1:
        level = max(0, level - 1)
        notes.append("the source is unverified, so impact is reduced")

    if reaction.already_reacted:
        level = max(0, level - 1)
        notes.append("the price has already moved since publication, so the unpriced impact is lower")

    return order[level], notes


def analyse_article(
    article: NewsArticle,
    context: CompanyContext,
    classification: Optional[Classification] = None,
) -> NewsAnalysis:
    """One article, fully analysed, with every input to the verdict attached."""
    classification = classification or classify(article.text)
    amounts = parse_amounts(article.text)
    execution_years = parse_execution_years(article.text)
    materiality = assess_materiality(
        amounts, context, execution_years, classification.category
    )
    reaction = measure_reaction(article, context)
    relevance, relevance_reason = assess_relevance(article, context)
    sentiment, cues, sentiment_reason = _sentiment(classification.category, article.text)
    impact, impact_notes = _impact(
        classification.category, materiality, reaction, article.source_tier, relevance
    )

    if sentiment == "POSITIVE":
        catalyst = "potential catalyst"
    elif sentiment == "NEGATIVE":
        catalyst = "potential risk"
    elif sentiment == "MIXED":
        catalyst = "both a catalyst and a risk"
    else:
        catalyst = "neither"

    confidence_inputs = [
        classification.confidence,
        "high" if relevance == "primary subject" else "low",
        "high" if TIER_RANK.get(article.source_tier, 1) >= 3 else "low",
        "high" if materiality.band else "low",
    ]
    high_count = confidence_inputs.count("high")
    confidence = "high" if high_count >= 3 else ("medium" if high_count == 2 else "low")

    age = article.age_hours
    explanation_parts = [
        f"Classified as {classification.label.lower()} ({classification.confidence} confidence). "
        f"{classification.detail}",
        f"Direction read as {sentiment}: {sentiment_reason}"
        + (
            f" (cues: {', '.join(cues['positive'] + cues['negative'])})"
            if cues["positive"] or cues["negative"]
            else ""
        )
        + ".",
        materiality.detail or (materiality.reason and f"Materiality not measured: {materiality.reason}.") or "",
        reaction.detail or (reaction.reason and f"Market response not measured: {reaction.reason}.") or "",
        f"Relevance: {relevance} - {relevance_reason}.",
        f"Impact {impact} because " + "; ".join(impact_notes) + ".",
        f"Source: {TIER_LABEL.get(article.source_tier, article.source_tier)}"
        + (f" ({article.provider_name})" if article.provider_name else "")
        + (f", published about {age:.0f} h ago" if age is not None else ", publication time unknown")
        + ".",
    ]
    if sentiment == "POSITIVE":
        explanation_parts.append(
            "Favourable news does not guarantee a favourable price move; the market may have "
            "expected it, or may weigh it differently."
        )
    if article.source_tier in ("aggregator", "unverified"):
        explanation_parts.append(
            "This is not an exchange filing or a company announcement, so treat the specifics "
            "as reported rather than confirmed."
        )

    return NewsAnalysis(
        article=article, classification=classification, sentiment=sentiment, impact=impact,
        horizon=HORIZON.get(classification.category, "MEDIUM-TERM"), catalyst_or_risk=catalyst,
        company_relevance=relevance, confidence=confidence,
        source_reliability=TIER_LABEL.get(article.source_tier, article.source_tier),
        explanation=" ".join(p for p in explanation_parts if p), amounts=amounts,
        materiality=materiality, market_reaction=reaction, direction_cues=cues,
    )


def analyse_articles(
    articles: Sequence[NewsArticle], context: CompanyContext
) -> List[NewsAnalysis]:
    return [analyse_article(a, context) for a in articles]
