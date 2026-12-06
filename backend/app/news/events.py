"""Corporate events and catalyst tracking (Phase 5, step 5).

Every event here comes from a date the provider actually published. Nothing is
inferred: a quarterly result is not assumed to land "about three months after
the last one", because a guessed date in an events calendar is indistinguishable
from a real one once it is on screen.

Event kinds the brief lists that no free source dates - board meetings, bonus
and rights issues, mergers, order wins, regulatory actions - are reported in
``unsupported`` with the reason, and are reachable through the news engine
instead, labelled as news rather than as a filing.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Sequence

from app.data.fundamentals_base import (
    UNSUPPORTED_EVENTS,
    CorporateEvent,
    EventsFetchResult,
    Freshness,
)

Importance = str  # HIGH | MEDIUM | LOW

#: How soon an upcoming event starts mattering to a swing-trading horizon.
IMMINENT_DAYS = 7
NEAR_DAYS = 21

BASE_IMPORTANCE: Dict[str, Importance] = {
    "earnings": "HIGH",
    "merger": "HIGH",
    "acquisition": "HIGH",
    "regulatory": "HIGH",
    "split": "MEDIUM",
    "bonus": "MEDIUM",
    "rights": "MEDIUM",
    "dividend": "LOW",
    "ex_dividend": "MEDIUM",
    "board_meeting": "MEDIUM",
    "order": "MEDIUM",
    "other": "LOW",
}

CATALYST_NOTES: Dict[str, str] = {
    "earnings": (
        "Results are the single scheduled event most likely to reprice a stock. An open swing "
        "position carries event risk through the announcement that chart structure cannot see."
    ),
    "ex_dividend": (
        "The price adjusts downward by roughly the dividend on the ex-date. That drop is "
        "mechanical, not a breakdown, and a stop placed just below support can be taken out by it."
    ),
    "dividend": "A payment date is a cash-flow event for holders; it rarely moves the price by itself.",
    "split": (
        "A split changes the share count, not the value. Historical chart levels before the "
        "split are on the old scale unless the series is adjusted."
    ),
}


@dataclass
class AssessedEvent:
    event: CorporateEvent
    importance: Importance = "LOW"
    days_away: Optional[int] = None
    timing: str = ""
    potential_catalyst: Optional[str] = None
    potential_risk: Optional[str] = None
    note: str = ""

    @property
    def is_upcoming(self) -> bool:
        return self.days_away is not None and self.days_away >= 0


@dataclass
class EventIntelligence:
    symbol: str
    upcoming: List[AssessedEvent] = field(default_factory=list)
    past: List[AssessedEvent] = field(default_factory=list)
    unsupported: Dict[str, str] = field(default_factory=lambda: dict(UNSUPPORTED_EVENTS))
    errors: Dict[str, str] = field(default_factory=dict)
    source: Optional[str] = None
    retrieved_at: Optional[datetime] = None
    summary: str = ""
    #: Set when nothing at all could be retrieved.
    unavailable_reason: Optional[str] = None

    @property
    def freshness(self) -> Optional[Freshness]:
        return Freshness(retrieved_at=self.retrieved_at) if self.retrieved_at else None

    @property
    def next_event(self) -> Optional[AssessedEvent]:
        return self.upcoming[0] if self.upcoming else None

    @property
    def event_risk_within(self) -> Optional[int]:
        """Days to the next event that carries real risk, if any.

        Earnings count even when the date is only the provider's estimate. The
        provider's earnings dates are nearly always estimated, so requiring a
        confirmed date here would silence the single most useful cross-view
        warning - a technical setup running into results - on almost every
        symbol. The importance field stays honest about the estimate; this
        property is about whether to warn at all.
        """
        for assessed in self.upcoming:
            if assessed.importance == "HIGH" or assessed.event.kind == "earnings":
                return assessed.days_away
        return None

    def timeline(self) -> List[AssessedEvent]:
        """Past then upcoming, oldest first - the order a timeline renders in."""
        return sorted(
            self.past + self.upcoming,
            key=lambda a: a.event.event_date or date.min,
        )


def _timing_words(days: Optional[int]) -> str:
    if days is None:
        return "no date published"
    if days < 0:
        return f"{abs(days)} day(s) ago"
    if days == 0:
        return "today"
    if days <= IMMINENT_DAYS:
        return f"in {days} day(s) - imminent"
    if days <= NEAR_DAYS:
        return f"in {days} day(s)"
    return f"in {days} day(s)"


def assess_event(event: CorporateEvent, today: Optional[date] = None) -> AssessedEvent:
    today = today or datetime.now(timezone.utc).date()
    days = event.days_away(today)
    importance = BASE_IMPORTANCE.get(event.kind, "LOW")

    # An estimated date carries less weight than a confirmed one, and a past
    # event is history rather than a pending catalyst.
    if event.status == "estimated" and importance == "HIGH":
        importance = "MEDIUM"
    if days is not None and days < 0 and importance == "HIGH":
        importance = "MEDIUM"

    out = AssessedEvent(
        event=event, importance=importance, days_away=days, timing=_timing_words(days)
    )

    if event.kind == "earnings":
        if days is not None and days >= 0:
            out.potential_catalyst = (
                "Results can reprice the stock in either direction; a beat or an upgraded "
                "outlook is the upside case."
            )
            out.potential_risk = (
                f"Binary event risk {out.timing}. The outcome is not predictable from the "
                f"chart, and a gap through a stop level is possible."
            )
        else:
            out.potential_catalyst = "Already reported; the market has had time to price it."
    elif event.kind == "ex_dividend" and days is not None and days >= 0:
        out.potential_risk = (
            f"The price adjusts down by about the dividend on this date ({out.timing}), which "
            f"can trigger a stop without the trend changing."
        )
    elif event.kind == "split" and days is not None and days >= 0:
        out.potential_risk = (
            "Share count and price scale change; chart levels set before the split do not "
            "carry over unless the series is adjusted."
        )
    elif event.kind == "dividend" and days is not None and days >= 0:
        out.potential_catalyst = "A cash payment to holders of record."

    if event.status == "estimated":
        out.note = (
            "Date is the provider's estimate and is frequently revised. Do not plan an exit "
            "around it without confirming from the company."
        )
    elif event.status == "historical":
        out.note = "Realised event, included for context."

    base_note = CATALYST_NOTES.get(event.kind)
    if base_note:
        out.note = f"{out.note} {base_note}".strip()
    return out


def build_event_intelligence(
    fetched: Optional[EventsFetchResult], today: Optional[date] = None
) -> EventIntelligence:
    today = today or datetime.now(timezone.utc).date()

    if fetched is None:
        return EventIntelligence(
            symbol="",
            unavailable_reason="No corporate-event fetch was attempted for this symbol.",
            summary="Corporate events were not retrieved, so nothing is known about scheduled events.",
        )

    out = EventIntelligence(
        symbol=fetched.symbol, source=fetched.source, retrieved_at=fetched.retrieved_at,
        errors=dict(fetched.errors), unsupported=dict(fetched.unsupported),
    )

    for event in fetched.events:
        assessed = assess_event(event, today)
        if assessed.is_upcoming:
            out.upcoming.append(assessed)
        else:
            out.past.append(assessed)

    out.upcoming.sort(key=lambda a: a.days_away if a.days_away is not None else 10_000)
    out.past.sort(key=lambda a: a.event.event_date or date.min, reverse=True)

    if not fetched.events:
        out.unavailable_reason = (
            f"The provider published no dated corporate events for {fetched.symbol}. "
            + (
                f"Fetch problems: {'; '.join(f'{k} -> {v}' for k, v in fetched.errors.items())}. "
                if fetched.errors
                else ""
            )
            + "This means no dates were available - not that the company has no events scheduled."
        )
        out.summary = out.unavailable_reason
        return out

    high = [a for a in out.upcoming if a.importance == "HIGH"]
    parts = [
        f"{len(out.upcoming)} upcoming and {len(out.past)} past event(s) from "
        f"{fetched.source}."
    ]
    if out.next_event:
        parts.append(
            f"Next: {out.next_event.event.title} {out.next_event.timing} "
            f"({out.next_event.event.status})."
        )
    if high:
        parts.append(f"{len(high)} high-importance event(s) scheduled.")
    if out.errors:
        parts.append(f"{len(out.errors)} event source(s) failed and are listed.")
    parts.append(
        f"{len(out.unsupported)} event type(s) cannot be sourced at all and are listed "
        f"with reasons."
    )
    out.summary = " ".join(parts)
    return out


def events_from_news(groups: Sequence, today: Optional[date] = None) -> List[Dict[str, str]]:
    """Event-shaped news items, labelled as news so they are never mistaken for filings.

    ``groups`` is a sequence of EventGroup. Only categories that describe a
    corporate event are surfaced, and each carries the outlet that reported it.
    """
    today = today or datetime.now(timezone.utc).date()
    wanted = {
        "ma": "Merger / acquisition",
        "orders_contracts": "Order or contract",
        "regulatory": "Regulatory development",
        "fundraising": "Fundraising / capital action",
        "management": "Management change",
        "promoter": "Promoter activity",
    }
    out: List[Dict[str, str]] = []
    for group in groups:
        analysis = group.representative
        label = wanted.get(analysis.classification.category)
        if not label:
            continue
        published = analysis.article.published_at
        out.append(
            {
                "kind": analysis.classification.category,
                "label": label,
                "title": analysis.article.title,
                "date": published.date().isoformat() if published else "",
                "source": analysis.article.provider_name or "unknown",
                "reliability": analysis.source_reliability,
                "impact": analysis.impact,
                "sentiment": analysis.sentiment,
                "provenance": (
                    "Reported by a news source, not an exchange filing. The date is the "
                    "publication date, not a confirmed event date."
                ),
            }
        )
    return out
