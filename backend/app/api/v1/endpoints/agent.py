"""Phase 11 — Agent API endpoints."""

from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from app.schemas.agent import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationOut,
    ConversationUpdate,
    MessageOut,
    MonitoringTaskCreate,
    MonitoringTaskOut,
    MonitoringTaskUpdate,
)
from app.services.agent_service import AgentService

router = APIRouter()
logger = logging.getLogger(__name__)


def _get_db_safe():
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


def _svc(db=Depends(_get_db_safe)) -> AgentService:
    return AgentService(db)


# ---------------------------------------------------------------------------
# Conversations
# ---------------------------------------------------------------------------

@router.get("/conversations", response_model=List[ConversationOut])
def list_conversations(svc: AgentService = Depends(_svc)):
    return svc.list_conversations()


@router.post("/conversations", response_model=ConversationOut, status_code=201)
def create_conversation(data: ConversationCreate, svc: AgentService = Depends(_svc)):
    conv = svc.create_conversation(data)
    return {**conv.__dict__, "message_count": 0}


@router.get("/conversations/{conversation_id}", response_model=ConversationOut)
def get_conversation(conversation_id: int, svc: AgentService = Depends(_svc)):
    conv = svc.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    return {**conv.__dict__, "message_count": len(conv.messages)}


@router.patch("/conversations/{conversation_id}", response_model=ConversationOut)
def update_conversation(
    conversation_id: int, data: ConversationUpdate, svc: AgentService = Depends(_svc)
):
    conv = svc.update_conversation(conversation_id, data)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    return {**conv.__dict__, "message_count": len(conv.messages)}


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: int, svc: AgentService = Depends(_svc)):
    if not svc.delete_conversation(conversation_id):
        raise HTTPException(404, "Conversation not found")


@router.get("/conversations/{conversation_id}/messages", response_model=List[MessageOut])
def get_messages(conversation_id: int, svc: AgentService = Depends(_svc)):
    conv = svc.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    return svc.get_messages(conversation_id)


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

@router.post("/chat", response_model=ChatResponse)
def chat(data: ChatRequest, svc: AgentService = Depends(_svc)):
    try:
        result = svc.chat(message=data.message, conversation_id=data.conversation_id)
        return result
    except Exception as exc:
        # Log the full traceback so it appears in uvicorn output
        logger.exception("Agent chat error for message %r: %s", data.message, exc)
        # Return a valid ChatResponse so the frontend renders the error gracefully
        # rather than showing "Failed to get a response"
        return ChatResponse(
            conversation_id=data.conversation_id or 0,
            message_id=0,
            content=(
                "⚠️ I encountered an error processing your request. "
                "The backend logged the details. Please check the uvicorn console "
                f"for the full traceback. Error: {type(exc).__name__}: {exc}"
            ),
            intent="GENERAL_QUESTION",
            tool_calls=[],
            critic={"verdict": "FAIL", "issues": [str(exc)], "confidence": 0.0},
            needs_confirm=False,
        )


# ---------------------------------------------------------------------------
# Monitoring tasks
# ---------------------------------------------------------------------------

@router.get("/monitoring", response_model=List[MonitoringTaskOut])
def list_monitoring(status: Optional[str] = None, svc: AgentService = Depends(_svc)):
    return svc.list_monitoring_tasks(status=status)


@router.post("/monitoring", response_model=MonitoringTaskOut, status_code=201)
def create_monitoring(data: MonitoringTaskCreate, svc: AgentService = Depends(_svc)):
    return svc.create_monitoring_task(data)


@router.get("/monitoring/{task_id}", response_model=MonitoringTaskOut)
def get_monitoring(task_id: int, svc: AgentService = Depends(_svc)):
    task = svc.get_monitoring_task(task_id)
    if not task:
        raise HTTPException(404, "Monitoring task not found")
    return task


@router.patch("/monitoring/{task_id}", response_model=MonitoringTaskOut)
def update_monitoring(
    task_id: int, data: MonitoringTaskUpdate, svc: AgentService = Depends(_svc)
):
    task = svc.update_monitoring_task(task_id, data)
    if not task:
        raise HTTPException(404, "Monitoring task not found")
    return task


@router.delete("/monitoring/{task_id}", status_code=204)
def delete_monitoring(task_id: int, svc: AgentService = Depends(_svc)):
    if not svc.delete_monitoring_task(task_id):
        raise HTTPException(404, "Monitoring task not found")
