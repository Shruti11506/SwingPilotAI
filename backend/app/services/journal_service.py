"""Journal service — DB operations for Phase 10."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.journal.behavior import (
    detect_patterns,
    generate_insights,
    generate_summary,
    score_process,
)
from app.journal.lessons import extract_lessons, improvement_suggestions, top_setups
from app.journal.stats import (
    avg_r_multiple,
    by_dimension,
    expectancy,
    max_drawdown_pct,
    profit_factor,
    sharpe_ratio,
    streak,
    win_rate,
    _safe_div,
)
from app.models.journal import (
    EntryTagLink,
    JournalEntry,
    JournalInsight,
    MistakePattern,
    TradeTag,
)

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# P&L helpers
# ---------------------------------------------------------------------------

def _compute_pnl(entry: JournalEntry) -> None:
    """Recompute pnl, pnl_pct, r_multiple, outcome on the entry in-place."""
    if entry.exit_price is None or entry.entry_price is None:
        entry.pnl = None
        entry.pnl_pct = None
        entry.r_multiple = None
        entry.outcome = "open"
        return

    ep = float(entry.entry_price)
    xp = float(entry.exit_price)
    shares = float(entry.shares)
    direction = entry.direction or "long"

    if direction == "long":
        raw_pnl = (xp - ep) * shares
    else:
        raw_pnl = (ep - xp) * shares

    entry.pnl = round(raw_pnl, 4)
    entry.pnl_pct = round(_safe_div(raw_pnl, ep * shares), 6) if ep * shares else None

    if entry.stop_loss is not None:
        sl = float(entry.stop_loss)
        risk_per_share = abs(ep - sl)
        if risk_per_share > 0:
            gain_per_share = abs(xp - ep)
            signed = gain_per_share / risk_per_share if direction == "long" else -gain_per_share / risk_per_share
            entry.r_multiple = round(signed if (direction == "long" and xp >= ep) or (direction == "short" and xp <= ep) else -gain_per_share / risk_per_share, 4)

    if raw_pnl > 0:
        entry.outcome = "win"
    elif raw_pnl < 0:
        entry.outcome = "loss"
    else:
        entry.outcome = "breakeven"


# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------

def list_tags(db: Session) -> List[TradeTag]:
    return db.query(TradeTag).order_by(TradeTag.name).all()


def create_tag(db: Session, name: str, colour: str = "#6B7280") -> TradeTag:
    tag = TradeTag(name=name.strip(), colour=colour)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


def delete_tag(db: Session, tag_id: int) -> bool:
    tag = db.get(TradeTag, tag_id)
    if not tag:
        return False
    db.delete(tag)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Entries
# ---------------------------------------------------------------------------

def _attach_tags(db: Session, entry: JournalEntry, tag_ids: List[int]) -> None:
    db.query(EntryTagLink).filter(EntryTagLink.entry_id == entry.id).delete()
    for tid in tag_ids:
        link = EntryTagLink(entry_id=entry.id, tag_id=tid)
        db.add(link)


def _run_ai(db: Session, entry: JournalEntry) -> None:
    """Generate AI summary + score + insights, persisting them."""
    row = {
        "id": entry.id,
        "symbol": entry.symbol,
        "direction": entry.direction,
        "pnl": float(entry.pnl) if entry.pnl is not None else None,
        "r_multiple": float(entry.r_multiple) if entry.r_multiple is not None else None,
        "outcome": entry.outcome,
        "emotion_score": entry.emotion_score,
        "followed_plan": entry.followed_plan,
        "setup_type": entry.setup_type,
        "market_condition": entry.market_condition,
        "stop_loss": float(entry.stop_loss) if entry.stop_loss is not None else None,
        "take_profit": float(entry.take_profit) if entry.take_profit is not None else None,
        "pre_trade_notes": entry.pre_trade_notes or "",
        "post_trade_notes": entry.post_trade_notes or "",
        "lessons_learned": entry.lessons_learned or "",
    }
    entry.ai_score = score_process(row)
    entry.ai_summary = generate_summary(row)

    # Remove old insights, re-generate
    db.query(JournalInsight).filter(JournalInsight.entry_id == entry.id).delete()
    for ins_data in generate_insights(row):
        ins = JournalInsight(
            entry_id=entry.id,
            category=ins_data["category"],
            severity=ins_data["severity"],
            title=ins_data["title"],
            body=ins_data["body"],
        )
        db.add(ins)


def list_entries(
    db: Session,
    symbol: Optional[str] = None,
    outcome: Optional[str] = None,
    setup_type: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[JournalEntry]:
    q = db.query(JournalEntry)
    if symbol:
        q = q.filter(JournalEntry.symbol == symbol.upper())
    if outcome:
        q = q.filter(JournalEntry.outcome == outcome)
    if setup_type:
        q = q.filter(JournalEntry.setup_type == setup_type)
    if start_date:
        q = q.filter(JournalEntry.entry_date >= start_date)
    if end_date:
        q = q.filter(JournalEntry.entry_date <= end_date)
    return q.order_by(JournalEntry.entry_date.desc()).offset(offset).limit(limit).all()


def get_entry(db: Session, entry_id: int) -> Optional[JournalEntry]:
    return db.get(JournalEntry, entry_id)


def create_entry(db: Session, data: Dict[str, Any]) -> JournalEntry:
    tag_ids = data.pop("tag_ids", [])
    entry = JournalEntry(**data)
    _compute_pnl(entry)
    db.add(entry)
    db.flush()   # get entry.id
    _attach_tags(db, entry, tag_ids)
    _run_ai(db, entry)
    db.commit()
    db.refresh(entry)
    return entry


def update_entry(db: Session, entry_id: int, data: Dict[str, Any]) -> Optional[JournalEntry]:
    entry = db.get(JournalEntry, entry_id)
    if not entry:
        return None
    tag_ids = data.pop("tag_ids", None)
    for k, v in data.items():
        if v is not None:
            setattr(entry, k, v)
    _compute_pnl(entry)
    if tag_ids is not None:
        _attach_tags(db, entry, tag_ids)
    _run_ai(db, entry)
    db.commit()
    db.refresh(entry)
    return entry


def delete_entry(db: Session, entry_id: int) -> bool:
    entry = db.get(JournalEntry, entry_id)
    if not entry:
        return False
    db.delete(entry)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

def _entries_to_dicts(entries: List[JournalEntry]) -> List[Dict[str, Any]]:
    return [
        {
            "id": e.id,
            "pnl": float(e.pnl) if e.pnl is not None else None,
            "pnl_pct": float(e.pnl_pct) if e.pnl_pct is not None else None,
            "r_multiple": float(e.r_multiple) if e.r_multiple is not None else None,
            "outcome": e.outcome or "open",
            "setup_type": e.setup_type,
            "timeframe": e.timeframe,
            "market_condition": e.market_condition,
            "emotion_score": e.emotion_score,
            "followed_plan": e.followed_plan,
            "stop_loss": float(e.stop_loss) if e.stop_loss is not None else None,
            "take_profit": float(e.take_profit) if e.take_profit is not None else None,
            "pre_trade_notes": e.pre_trade_notes or "",
            "post_trade_notes": e.post_trade_notes or "",
            "lessons_learned": e.lessons_learned or "",
            "ai_score": e.ai_score,
        }
        for e in entries
    ]


def get_stats(db: Session) -> Dict[str, Any]:
    entries = db.query(JournalEntry).order_by(JournalEntry.entry_date).all()
    rows = _entries_to_dicts(entries)

    outcomes = [r["outcome"] for r in rows]
    pnls = [r["pnl"] for r in rows if r["pnl"] is not None]
    rs = [r["r_multiple"] for r in rows]
    scores = [r["ai_score"] for r in rows if r["ai_score"] is not None]

    # Plan follow rate
    planned = [r for r in rows if r["followed_plan"] is not None]
    plan_follow = _safe_div(sum(1 for r in planned if r["followed_plan"]), len(planned)) if planned else 0.0

    # Emotion avg
    emotions = [r["emotion_score"] for r in rows if r["emotion_score"] is not None]
    avg_emotion = _safe_div(sum(emotions), len(emotions)) if emotions else 0.0

    # Cumulative pnl for drawdown
    cum = []
    total = 0.0
    for p in pnls:
        total += p
        cum.append(total)

    return {
        "total_entries": len(rows),
        "closed_entries": sum(1 for o in outcomes if o in ("win", "loss", "breakeven")),
        "win_rate": round(win_rate(outcomes), 4),
        "avg_r_multiple": round(avg_r_multiple(rs), 4),
        "profit_factor": round(profit_factor(pnls), 4),
        "expectancy": round(expectancy(pnls, outcomes), 4),
        "sharpe_ratio": round(sharpe_ratio(pnls), 4),
        "max_drawdown_pct": round(max_drawdown_pct(cum), 4),
        "avg_process_score": round(_safe_div(sum(scores), len(scores)), 2) if scores else 0.0,
        "plan_follow_rate": round(plan_follow, 4),
        "avg_emotion_score": round(avg_emotion, 2),
        "streak": streak(outcomes),
        "by_setup": by_dimension(rows, "setup_type"),
        "by_market_condition": by_dimension(rows, "market_condition"),
        "by_timeframe": by_dimension(rows, "timeframe"),
    }


# ---------------------------------------------------------------------------
# Knowledge base
# ---------------------------------------------------------------------------

def get_knowledge_base(db: Session) -> Dict[str, Any]:
    entries = db.query(JournalEntry).all()
    rows = _entries_to_dicts(entries)

    # Stats needed for suggestions
    outcomes = [r["outcome"] for r in rows]
    rs = [r["r_multiple"] for r in rows if r["r_multiple"] is not None]
    planned = [r for r in rows if r["followed_plan"] is not None]
    plan_follow = _safe_div(sum(1 for r in planned if r["followed_plan"]), len(planned)) if planned else 0.0
    emotions = [r["emotion_score"] for r in rows if r["emotion_score"] is not None]
    avg_emotion = _safe_div(sum(emotions), len(emotions)) if emotions else 5.0

    return {
        "top_lessons": extract_lessons(rows)[:10],
        "top_setups": top_setups(rows),
        "improvement_suggestions": improvement_suggestions(
            win_rate(outcomes),
            avg_r_multiple(rs),
            plan_follow,
            avg_emotion,
        ),
    }


# ---------------------------------------------------------------------------
# Mistake patterns
# ---------------------------------------------------------------------------

def refresh_patterns(db: Session) -> List[MistakePattern]:
    """Recompute patterns from all closed entries and sync to DB."""
    entries = db.query(JournalEntry).filter(
        JournalEntry.outcome.in_(["win", "loss", "breakeven"])
    ).all()
    rows = _entries_to_dicts(entries)
    detected = detect_patterns(rows)

    for pd in detected:
        existing = db.query(MistakePattern).filter(MistakePattern.name == pd["name"]).first()
        last_seen = date.today()
        if existing:
            existing.occurrences = pd["occurrences"]
            existing.total_pnl_impact = pd["total_pnl_impact"]
            existing.entry_ids = pd["entry_ids"]
            existing.last_seen = last_seen
        else:
            mp = MistakePattern(
                name=pd["name"],
                category=pd["category"],
                description=pd["description"],
                suggestion=pd["suggestion"],
                occurrences=pd["occurrences"],
                total_pnl_impact=pd["total_pnl_impact"],
                entry_ids=pd["entry_ids"],
                last_seen=last_seen,
            )
            db.add(mp)
    db.commit()
    return db.query(MistakePattern).order_by(MistakePattern.occurrences.desc()).all()


def list_patterns(db: Session) -> List[MistakePattern]:
    return db.query(MistakePattern).order_by(MistakePattern.occurrences.desc()).all()


# ---------------------------------------------------------------------------
# AI context (for personalised assistant)
# ---------------------------------------------------------------------------

def get_ai_context(db: Session) -> Dict[str, Any]:
    entries = db.query(JournalEntry).order_by(JournalEntry.entry_date.desc()).limit(50).all()
    rows = _entries_to_dicts(entries)

    outcomes = [r["outcome"] for r in rows]
    rs = [r["r_multiple"] for r in rows if r["r_multiple"] is not None]
    planned = [r for r in rows if r["followed_plan"] is not None]
    plan_follow = _safe_div(sum(1 for r in planned if r["followed_plan"]), len(planned)) if planned else 0.0

    # Top setup
    setups_ranked = top_setups(rows, limit=1)
    top_setup = setups_ranked[0]["setup_type"] if setups_ranked else None

    # Recent lessons
    recent_lessons = [
        r["lessons_learned"][:100]
        for r in rows[:10]
        if r.get("lessons_learned", "").strip()
    ]

    patterns_count = db.query(MistakePattern).count()

    wr = win_rate(outcomes)
    avg_r = avg_r_multiple(rs)

    summary_parts = []
    summary_parts.append(f"Win rate: {wr:.0%}.")
    summary_parts.append(f"Avg R-multiple: {avg_r:.2f}R.")
    summary_parts.append(f"Plan adherence: {plan_follow:.0%}.")
    if top_setup:
        summary_parts.append(f"Best setup: {top_setup}.")
    if patterns_count:
        summary_parts.append(f"{patterns_count} recurring mistake pattern(s) detected.")

    return {
        "summary": " ".join(summary_parts),
        "win_rate": round(wr, 4),
        "avg_r": round(avg_r, 4),
        "top_setup": top_setup,
        "plan_follow_rate": round(plan_follow, 4),
        "recent_lessons": recent_lessons,
        "patterns_detected": patterns_count,
    }
