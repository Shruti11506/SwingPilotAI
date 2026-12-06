"""News deduplication and event grouping (Phase 5, step 4).

Twelve outlets covering one order win is one catalyst, not twelve. Counting it
twelve times would inflate every "positive news" tally in the research report,
so grouping happens before any counting.

How a group is decided - all three signals, not just text:

  * Title similarity, as the OVERLAP COEFFICIENT of content words -
    |A and B| / min(|A|, |B|) - rather than Jaccard. Jaccard punishes a long
    headline paired with a short one, which is exactly the common case: "Acme
    bags Rs 1,200 crore order from NHAI to be executed over three years" and
    "Acme wins Rs 1,200 crore highway contract" are the same event, and Jaccard
    scored them 18%.
  * The numeric signature. Two stories quoting the same 1,200 crore are far
    more likely to be the same event than two that quote different figures, and
    two quoting *different* figures are held apart even when the wording is
    close.
  * Publication proximity. The same words six weeks apart are usually a
    follow-up or a recurrence, not a duplicate.
  * The analysed category and direction, when available. This is what keeps
    "Acme raises Rs 500 crore via NCD" apart from "Acme repays Rs 500 crore
    debt": same company, same figure, same week, near-identical wording - and
    opposite events. Text similarity alone merges them; opposing sentiment
    inside one category does not.

Attribution is kept for every member, which the brief requires: the group
reports which outlets carried it, and the representative is the most
authoritative source in the group, not the first one the provider returned.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

from app.data.fundamentals_base import TIER_RANK, NewsArticle
from app.news.analyze import NewsAnalysis

#: Overlap coefficient at or above which two titles are the same story.
SIMILARITY_THRESHOLD = 0.55
#: Lower bar when the numeric signature matches exactly.
SIMILARITY_WITH_SAME_NUMBERS = 0.40
#: Beyond this gap, similar wording is a follow-up rather than a duplicate.
MAX_HOURS_APART = 96.0
#: Inside this tighter window, an identical rupee figure in the same category is
#: accepted as one event even when the wording barely overlaps. "Bags Rs 1,200
#: crore NHAI order" and "wins Rs 1,200 crore highway contract" share almost no
#: vocabulary and are plainly the same award; lexical matching alone cannot see
#: that, and the same-figure coincidence is far less likely than the rewrite.
SAME_FIGURE_WINDOW_HOURS = 48.0
SIMILARITY_WITH_SAME_NUMBERS_TIGHT = 0.2

_STOPWORDS: Set[str] = {
    "a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "for", "with", "as",
    "at", "by", "from", "is", "are", "was", "were", "be", "been", "it", "its", "this",
    "that", "these", "those", "has", "have", "had", "will", "would", "can", "could",
    "after", "amid", "over", "into", "up", "down", "new", "says", "said", "report",
    "reports", "shares", "share", "stock", "stocks", "price", "nse", "bse", "sensex",
    "nifty", "today", "live", "updates", "update", "crore", "cr", "rs", "inr", "million",
    "billion", "percent", "pc", "year", "years", "q1", "q2", "q3", "q4", "fy",
}


def _content_words(text: str) -> List[str]:
    cleaned = "".join(ch.lower() if (ch.isalnum() or ch.isspace()) else " " for ch in text)
    return [w for w in cleaned.split() if len(w) > 2 and w not in _STOPWORDS]


def _shingles(text: str, size: int = 2) -> Set[str]:
    """Word bigrams plus single words - bigrams catch order, words catch recall."""
    words = _content_words(text)
    if not words:
        return set()
    out: Set[str] = set(words)
    out.update(" ".join(words[i : i + size]) for i in range(len(words) - size + 1))
    return out


def similarity(left: str, right: str) -> float:
    """Overlap coefficient on content words - robust to differing headline lengths."""
    a, b = set(_content_words(left)), set(_content_words(right))
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def jaccard(left: str, right: str) -> float:
    """Kept for the stricter symmetric comparison used on long summaries."""
    a, b = _shingles(left), _shingles(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def numeric_signature(text: str) -> Set[str]:
    """The figures a story quotes, normalised - its fingerprint."""
    out: Set[str] = set()
    token = ""
    for ch in text:
        if ch.isdigit() or ch in ".,":
            token += ch
        else:
            cleaned = token.replace(",", "").rstrip(".")
            if cleaned and any(c.isdigit() for c in cleaned):
                try:
                    out.add(f"{float(cleaned):g}")
                except ValueError:
                    pass
            token = ""
    cleaned = token.replace(",", "").rstrip(".")
    if cleaned and any(c.isdigit() for c in cleaned):
        try:
            out.add(f"{float(cleaned):g}")
        except ValueError:
            pass
    return out


def _hours_apart(left: NewsArticle, right: NewsArticle) -> Optional[float]:
    if left.published_at is None or right.published_at is None:
        return None
    return abs((left.published_at - right.published_at).total_seconds()) / 3600.0


def is_duplicate(left: NewsArticle, right: NewsArticle) -> Tuple[bool, str]:
    """Same event? With the reason, so grouping decisions are auditable."""
    if left.url and right.url and left.url == right.url:
        return True, "identical URL"

    gap = _hours_apart(left, right)
    if gap is not None and gap > MAX_HOURS_APART:
        return False, (
            f"published {gap:.0f} h apart, beyond the {MAX_HOURS_APART:.0f} h window, so this "
            f"is treated as a separate or follow-up story"
        )

    score = similarity(left.title, right.title)
    left_numbers = numeric_signature(left.title)
    right_numbers = numeric_signature(right.title)
    shared = left_numbers & right_numbers
    conflicting = bool(left_numbers and right_numbers and not shared)

    if conflicting and score < SIMILARITY_THRESHOLD + 0.2:
        return False, (
            f"titles overlap {score:.0%} but quote different figures "
            f"({sorted(left_numbers)} vs {sorted(right_numbers)}), so they are held apart"
        )
    if shared and score >= SIMILARITY_WITH_SAME_NUMBERS:
        return True, f"titles overlap {score:.0%} and share the figure(s) {sorted(shared)}"
    if (
        shared
        and score >= SIMILARITY_WITH_SAME_NUMBERS_TIGHT
        and gap is not None
        and gap <= SAME_FIGURE_WINDOW_HOURS
    ):
        return True, (
            f"titles overlap only {score:.0%} but quote the same figure(s) {sorted(shared)} "
            f"within {gap:.0f} h, which is a rewrite of one announcement rather than two"
        )
    if score >= SIMILARITY_THRESHOLD:
        return True, f"titles overlap {score:.0%}"
    return False, f"titles overlap only {score:.0%}"


def is_duplicate_analysis(left: NewsAnalysis, right: NewsAnalysis) -> Tuple[bool, str]:
    """Duplicate test with the analysed category and direction taken into account.

    Two items are the same event only if the text and figure evidence says so
    AND the analysis does not say they are opposite events.
    """
    textual, reason = is_duplicate(left.article, right.article)
    if not textual:
        return False, reason

    left_category = left.classification.category
    right_category = right.classification.category
    if left_category != right_category:
        return False, (
            f"{reason}, but they classify differently ({left_category} vs {right_category}), "
            f"so they are treated as separate events"
        )

    opposed = {"POSITIVE", "NEGATIVE"}
    if {left.sentiment, right.sentiment} == opposed:
        return False, (
            f"{reason} and both are {left_category} news, but the direction is opposite "
            f"({left.sentiment} vs {right.sentiment}). Same company, same figure and opposite "
            f"meaning is two events, not one"
        )
    return True, f"{reason}; same category ({left_category}) and compatible direction"


@dataclass
class EventGroup:
    """One real-world event, however many outlets carried it."""

    key: str
    representative: NewsAnalysis
    members: List[NewsAnalysis] = field(default_factory=list)
    #: outlet -> headline, so attribution survives grouping.
    attribution: Dict[str, str] = field(default_factory=dict)
    reasons: List[str] = field(default_factory=list)

    @property
    def source_count(self) -> int:
        return len(self.members)

    @property
    def corroborated(self) -> bool:
        """Several independent outlets carrying it is itself evidence."""
        return len({m.article.provider_name for m in self.members if m.article.provider_name}) > 1

    @property
    def best_tier(self) -> str:
        return max(
            (m.article.source_tier for m in self.members),
            key=lambda t: TIER_RANK.get(t, 1),
            default="unverified",
        )

    @property
    def summary(self) -> str:
        outlets = ", ".join(sorted(self.attribution)) or "unattributed"
        return (
            f"{self.representative.article.title} - carried by {self.source_count} item(s) "
            f"({outlets}). Counted once."
            + (" Corroborated by more than one outlet." if self.corroborated else "")
        )


@dataclass
class DedupeResult:
    groups: List[EventGroup] = field(default_factory=list)
    duplicates_removed: int = 0
    note: str = ""

    @property
    def unique_events(self) -> int:
        return len(self.groups)

    def analyses(self) -> List[NewsAnalysis]:
        """One analysis per event - what the report and the counts should use."""
        return [g.representative for g in self.groups]


def group_events(analyses: Sequence[NewsAnalysis]) -> DedupeResult:
    """Collapse analysed articles into events, newest and most reliable first."""
    result = DedupeResult()
    if not analyses:
        result.note = "No articles to group."
        return result

    ordered = sorted(
        analyses,
        key=lambda a: (
            a.article.published_at.timestamp() if a.article.published_at else 0.0,
            TIER_RANK.get(a.article.source_tier, 1),
        ),
        reverse=True,
    )

    for analysis in ordered:
        placed = False
        for group in result.groups:
            duplicate, reason = is_duplicate_analysis(group.representative, analysis)
            if not duplicate:
                continue
            group.members.append(analysis)
            group.reasons.append(f"{analysis.article.provider_name or 'unknown source'}: {reason}")
            if analysis.article.provider_name:
                group.attribution[analysis.article.provider_name] = analysis.article.title
            analysis.duplicate_of = group.key
            result.duplicates_removed += 1
            # Promote the more authoritative source to representative, keeping
            # the group's identity, so the quoted headline is the best sourced.
            if TIER_RANK.get(analysis.article.source_tier, 1) > TIER_RANK.get(
                group.representative.article.source_tier, 1
            ):
                group.representative = analysis
            placed = True
            break

        if not placed:
            group = EventGroup(
                key=analysis.article.id, representative=analysis, members=[analysis],
            )
            if analysis.article.provider_name:
                group.attribution[analysis.article.provider_name] = analysis.article.title
            result.groups.append(group)

    result.note = (
        f"{len(analyses)} article(s) collapsed into {len(result.groups)} event(s); "
        f"{result.duplicates_removed} duplicate(s) grouped rather than counted separately."
    )
    return result


def sentiment_counts(groups: Sequence[EventGroup]) -> Dict[str, int]:
    """Counts over EVENTS, not articles - the whole point of grouping."""
    out = {"POSITIVE": 0, "NEGATIVE": 0, "NEUTRAL": 0, "MIXED": 0}
    for group in groups:
        out[group.representative.sentiment] += 1
    return out


def impact_counts(groups: Sequence[EventGroup]) -> Dict[str, int]:
    out = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for group in groups:
        out[group.representative.impact] += 1
    return out
