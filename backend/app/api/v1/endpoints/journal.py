"""Phase 10 — AI Trading Journal API endpoints."""

from __future__ import annotations

from datetime import date
from typing import Generator, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from app.schemas.journal import (
    AIContextOut,
    EntryCreate,
    EntryOut,
    EntryUpdate,
    JournalStats,
    KnowledgeBaseOut,
    MistakePatternOut,
    TagCreate,
    TagOut,
)
from app.services import journal_service as svc

router = APIRouter(prefix="/journal", tags=["journal"])

_DB_UNAVAILABLE_MSG = "Database unavailable — please install PostgreSQL and psycopg."


def _get_db_safe() -> Generator:
    """Return a DB session, or None if the driver / server is unavailable."""
    try:
        from app.db.session import get_db
        gen = get_db()
        db = next(gen)
        try:
            yield db
        finally:
            try:
                next(gen)
            except StopIteration:
                pass
    except Exception:
        yield None


# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------

@router.get("/tags", response_model=List[TagOut])
def list_tags(db=Depends(_get_db_safe)):
    if db is None:
        return []
    return svc.list_tags(db)


@router.post("/tags", response_model=TagOut, status_code=201)
def create_tag(body: TagCreate, db=Depends(_get_db_safe)):
    if db is None:
        raise HTTPException(503, _DB_UNAVAILABLE_MSG)
    return svc.create_tag(db, body.name, body.colour)


@router.delete("/tags/{tag_id}", status_code=204)
def delete_tag(tag_id: int, db=Depends(_get_db_safe)):
    if db is None:
        raise HTTPException(503, _DB_UNAVAILABLE_MSG)
    if not svc.delete_tag(db, tag_id):
        raise HTTPException(404, "Tag not found")


# ---------------------------------------------------------------------------
# Entries
# ---------------------------------------------------------------------------

@router.get("/entries", response_model=List[EntryOut])
def list_entries(
    symbol: Optional[str] = None,
    outcome: Optional[str] = None,
    setup_type: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = Query(100, le=500),
    offset: int = 0,
    db=Depends(_get_db_safe),
):
    if db is None:
        return []
    entries = svc.list_entries(
        db,
        symbol=symbol,
        outcome=outcome,
        setup_type=setup_type,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    # Eagerly resolve tags and insights for serialisation
    result = []
    for e in entries:
        out = EntryOut.model_validate(e)
        out.tags = [TagOut.model_validate(link.tag) for link in e.tags]
        out.insights = [ins for ins in e.insights]  # type: ignore[assignment]
        result.append(out)
    return result


@router.get("/entries/{entry_id}", response_model=EntryOut)
def get_entry(entry_id: int, db=Depends(_get_db_safe)):
    if db is None:
        raise HTTPException(503, _DB_UNAVAILABLE_MSG)
    entry = svc.get_entry(db, entry_id)
    if not entry:
        raise HTTPException(404, "Entry not found")
    out = EntryOut.model_validate(entry)
    out.tags = [TagOut.model_validate(link.tag) for link in entry.tags]
    out.insights = list(entry.insights)  # type: ignore[assignment]
    return out


@router.post("/entries", response_model=EntryOut, status_code=201)
def create_entry(body: EntryCreate, db=Depends(_get_db_safe)):
    if db is None:
        raise HTTPException(503, _DB_UNAVAILABLE_MSG)
    data = body.model_dump()
    entry = svc.create_entry(db, data)
    out = EntryOut.model_validate(entry)
    out.tags = [TagOut.model_validate(link.tag) for link in entry.tags]
    out.insights = list(entry.insights)  # type: ignore[assignment]
    return out


@router.patch("/entries/{entry_id}", response_model=EntryOut)
def update_entry(entry_id: int, body: EntryUpdate, db=Depends(_get_db_safe)):
    if db is None:
        raise HTTPException(503, _DB_UNAVAILABLE_MSG)
    data = {k: v for k, v in body.model_dump().items() if v is not None}
    entry = svc.update_entry(db, entry_id, data)
    if not entry:
        raise HTTPException(404, "Entry not found")
    out = EntryOut.model_validate(entry)
    out.tags = [TagOut.model_validate(link.tag) for link in entry.tags]
    out.insights = list(entry.insights)  # type: ignore[assignment]
    return out


@router.delete("/entries/{entry_id}", status_code=204)
def delete_entry(entry_id: int, db=Depends(_get_db_safe)):
    if db is None:
        raise HTTPException(503, _DB_UNAVAILABLE_MSG)
    if not svc.delete_entry(db, entry_id):
        raise HTTPException(404, "Entry not found")


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@router.get("/stats", response_model=JournalStats)
def get_stats(db=Depends(_get_db_safe)):
    if db is None:
        from app.schemas.journal import StreakOut
        return JournalStats(
            total_entries=0, closed_entries=0,
            win_rate=0.0, avg_r_multiple=0.0, profit_factor=0.0,
            expectancy=0.0, sharpe_ratio=0.0, max_drawdown_pct=0.0,
            avg_process_score=0.0, plan_follow_rate=0.0, avg_emotion_score=0.0,
            streak=StreakOut(current=0, current_type=None, best_win=0, worst_loss=0),
            by_setup=[], by_market_condition=[], by_timeframe=[],
        )
    return svc.get_stats(db)


@router.get("/knowledge-base", response_model=KnowledgeBaseOut)
def get_knowledge_base(db=Depends(_get_db_safe)):
    if db is None:
        return KnowledgeBaseOut(top_lessons=[], top_setups=[], improvement_suggestions=[])
    return svc.get_knowledge_base(db)


@router.get("/patterns", response_model=List[MistakePatternOut])
def list_patterns(db=Depends(_get_db_safe)):
    if db is None:
        return []
    return svc.list_patterns(db)


@router.post("/patterns/refresh", response_model=List[MistakePatternOut])
def refresh_patterns(db=Depends(_get_db_safe)):
    if db is None:
        return []
    return svc.refresh_patterns(db)


@router.get("/ai-context", response_model=AIContextOut)
def get_ai_context(db=Depends(_get_db_safe)):
    if db is None:
        return AIContextOut(
            summary="Database unavailable — journal data will appear once PostgreSQL is connected.",
            win_rate=0.0, avg_r=0.0, top_setup=None,
            plan_follow_rate=0.0, recent_lessons=[], patterns_detected=0,
        )
    return svc.get_ai_context(db)
