"""Pydantic schemas for Phase 10 — AI Trading Journal."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Tag
# ---------------------------------------------------------------------------

class TagCreate(BaseModel):
    name: str = Field(..., max_length=64)
    colour: str = Field("#6B7280", max_length=16)


class TagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    colour: str


# ---------------------------------------------------------------------------
# Journal Entry
# ---------------------------------------------------------------------------

class EntryCreate(BaseModel):
    position_id: Optional[int] = None
    symbol: str = Field(..., max_length=16)
    direction: str = Field("long", pattern="^(long|short)$")
    entry_date: date
    exit_date: Optional[date] = None
    entry_price: float
    exit_price: Optional[float] = None
    shares: float
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    setup_type: Optional[str] = Field(None, max_length=64)
    timeframe: Optional[str] = Field(None, max_length=16)
    market_condition: Optional[str] = Field(None, max_length=32)
    emotion_score: Optional[int] = Field(None, ge=1, le=10)
    followed_plan: Optional[bool] = None
    pre_trade_notes: str = ""
    post_trade_notes: str = ""
    lessons_learned: str = ""
    extra: Dict[str, Any] = Field(default_factory=dict)
    tag_ids: List[int] = Field(default_factory=list)


class EntryUpdate(BaseModel):
    exit_date: Optional[date] = None
    exit_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    setup_type: Optional[str] = None
    timeframe: Optional[str] = None
    market_condition: Optional[str] = None
    emotion_score: Optional[int] = Field(None, ge=1, le=10)
    followed_plan: Optional[bool] = None
    pre_trade_notes: Optional[str] = None
    post_trade_notes: Optional[str] = None
    lessons_learned: Optional[str] = None
    extra: Optional[Dict[str, Any]] = None
    tag_ids: Optional[List[int]] = None


class InsightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    category: str
    severity: str
    title: str
    body: str
    created_at: datetime


class EntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    position_id: Optional[int]
    symbol: str
    direction: str
    entry_date: date
    exit_date: Optional[date]
    entry_price: float
    exit_price: Optional[float]
    shares: float
    stop_loss: Optional[float]
    take_profit: Optional[float]
    pnl: Optional[float]
    pnl_pct: Optional[float]
    r_multiple: Optional[float]
    outcome: Optional[str]
    setup_type: Optional[str]
    timeframe: Optional[str]
    market_condition: Optional[str]
    emotion_score: Optional[int]
    followed_plan: Optional[bool]
    pre_trade_notes: str
    post_trade_notes: str
    lessons_learned: str
    ai_summary: Optional[str]
    ai_score: Optional[int]
    extra: Dict[str, Any]
    created_at: datetime
    updated_at: datetime
    tags: List[TagOut] = Field(default_factory=list)
    insights: List[InsightOut] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Mistake pattern
# ---------------------------------------------------------------------------

class MistakePatternOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str
    category: str
    occurrences: int
    total_pnl_impact: float
    entry_ids: List[Any]
    suggestion: str
    last_seen: Optional[date]
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

class DimensionBreakdown(BaseModel):
    dimension: str
    value: str
    count: int
    win_rate: float
    total_pnl: float
    avg_pnl: float
    profit_factor: float


class StreakOut(BaseModel):
    current: int
    current_type: Optional[str]
    best_win: int
    worst_loss: int


class JournalStats(BaseModel):
    total_entries: int
    closed_entries: int
    win_rate: float
    avg_r_multiple: float
    profit_factor: float
    expectancy: float
    sharpe_ratio: float
    max_drawdown_pct: float
    avg_process_score: float
    plan_follow_rate: float
    avg_emotion_score: float
    streak: StreakOut
    by_setup: List[DimensionBreakdown]
    by_market_condition: List[DimensionBreakdown]
    by_timeframe: List[DimensionBreakdown]


class LessonOut(BaseModel):
    lesson: str
    source_entry_ids: List[Optional[int]]
    frequency: int


class TopSetupOut(BaseModel):
    setup_type: str
    count: int
    avg_r: float
    win_rate: float


class KnowledgeBaseOut(BaseModel):
    top_lessons: List[LessonOut]
    top_setups: List[TopSetupOut]
    improvement_suggestions: List[str]


class AIContextOut(BaseModel):
    summary: str
    win_rate: float
    avg_r: float
    top_setup: Optional[str]
    plan_follow_rate: float
    recent_lessons: List[str]
    patterns_detected: int
