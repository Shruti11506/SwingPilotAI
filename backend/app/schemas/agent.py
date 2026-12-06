"""Phase 11 — Agent Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Conversations
# ---------------------------------------------------------------------------

class ConversationCreate(BaseModel):
    title: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None


class ConversationUpdate(BaseModel):
    title: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None


class ConversationOut(BaseModel):
    id: int
    title: Optional[str]
    created_at: datetime
    updated_at: datetime
    meta: Optional[Dict[str, Any]]
    message_count: int = 0

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------

class MessageOut(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    intent: Optional[str]
    tool_calls: Optional[List[Any]]
    context_snapshot: Optional[Dict[str, Any]]
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Chat (request / response)
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[int] = None   # None → create new conversation


class ChatResponse(BaseModel):
    conversation_id: int
    message_id: int
    content: str
    intent: str
    tool_calls: List[Any]
    critic: Dict[str, Any]
    needs_confirm: bool


# ---------------------------------------------------------------------------
# Monitoring tasks
# ---------------------------------------------------------------------------

class MonitoringTaskCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=10)
    condition_type: str                # PRICE_ABOVE | PRICE_BELOW | TECHNICAL_SIGNAL | etc.
    condition_params: Dict[str, Any]
    note: Optional[str] = None


class MonitoringTaskUpdate(BaseModel):
    status: Optional[str] = None      # active | paused | cancelled
    note: Optional[str] = None
    condition_params: Optional[Dict[str, Any]] = None


class MonitoringTaskOut(BaseModel):
    id: int
    symbol: str
    condition_type: str
    condition_params: Dict[str, Any]
    status: str
    created_at: datetime
    last_checked_at: Optional[datetime]
    triggered_at: Optional[datetime]
    trigger_detail: Optional[Dict[str, Any]]
    note: Optional[str]

    class Config:
        from_attributes = True
