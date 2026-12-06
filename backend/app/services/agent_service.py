"""Phase 11 — Agent Service (DB operations + orchestrator bridge)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.agent import AgentConversation, AgentMessage, AgentMonitoringTask
from app.schemas.agent import (
    ConversationCreate,
    ConversationUpdate,
    MonitoringTaskCreate,
    MonitoringTaskUpdate,
)

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# In-memory fallback store (used when DB / psycopg is unavailable)
# ---------------------------------------------------------------------------
class _MemoryAgentStore:
    """Thread-local in-memory store — survives for the lifetime of the process."""

    def __init__(self):
        self._conv_id = 0
        self._msg_id  = 0
        self._convs: Dict[int, Dict] = {}
        self._msgs:  Dict[int, Dict] = {}

    # -- conversations -------------------------------------------------------
    def new_conv(self, title: str) -> Dict:
        self._conv_id += 1
        c = {"id": self._conv_id, "title": title,
             "created_at": _now(), "updated_at": _now(), "meta": {}}
        self._convs[self._conv_id] = c
        return c

    def get_conv(self, cid: int) -> Optional[Dict]:
        return self._convs.get(cid)

    def list_convs(self) -> List[Dict]:
        return sorted(self._convs.values(),
                      key=lambda c: c["updated_at"], reverse=True)

    def touch_conv(self, cid: int):
        if cid in self._convs:
            self._convs[cid]["updated_at"] = _now()

    # -- messages ------------------------------------------------------------
    def add_msg(self, conv_id: int, role: str, content: str,
                intent: str = "", tool_calls=None, ctx=None) -> Dict:
        self._msg_id += 1
        m = {"id": self._msg_id, "conversation_id": conv_id,
             "role": role, "content": content,
             "intent": intent or "",
             "tool_calls": tool_calls or [],
             "context_snapshot": ctx or {},
             "created_at": _now()}
        self._msgs[self._msg_id] = m
        return m

    def get_msgs(self, conv_id: int, limit: int = 10) -> List[Dict]:
        rows = [m for m in self._msgs.values() if m["conversation_id"] == conv_id]
        rows.sort(key=lambda m: m["id"])
        return rows[-limit:]


_mem = _MemoryAgentStore()


# ---------------------------------------------------------------------------
# Conversation CRUD
# ---------------------------------------------------------------------------

class AgentService:
    def __init__(self, db: Session):
        self.db = db

    # -- Conversations -------------------------------------------------------

    def _db_ok(self) -> bool:
        """Check if the DB session is usable."""
        try:
            self.db.execute(select(1))
            return True
        except Exception:
            return False

    def list_conversations(self) -> List[Dict[str, Any]]:
        if not self._db_ok():
            return [
                {**c, "message_count": sum(
                    1 for m in _mem._msgs.values()
                    if m["conversation_id"] == c["id"]
                )}
                for c in _mem.list_convs()
            ]
        count_sub = (
            select(
                AgentMessage.conversation_id,
                func.count(AgentMessage.id).label("cnt"),
            )
            .group_by(AgentMessage.conversation_id)
            .subquery()
        )
        rows = (
            self.db.execute(
                select(AgentConversation, count_sub.c.cnt)
                .outerjoin(count_sub, AgentConversation.id == count_sub.c.conversation_id)
                .order_by(AgentConversation.updated_at.desc())
            )
            .all()
        )
        return [
            {
                "id": c.id,
                "title": c.title,
                "created_at": c.created_at,
                "updated_at": c.updated_at,
                "meta": c.meta,
                "message_count": cnt or 0,
            }
            for c, cnt in rows
        ]

    def get_conversation(self, conversation_id: int) -> Optional[Any]:
        if not self._db_ok():
            return _mem.get_conv(conversation_id)
        return self.db.get(AgentConversation, conversation_id)

    def create_conversation(self, data: ConversationCreate) -> Any:
        if not self._db_ok():
            return _mem.new_conv(data.title)
        conv = AgentConversation(title=data.title, meta=data.meta)
        self.db.add(conv)
        self.db.commit()
        self.db.refresh(conv)
        return conv

    def update_conversation(self, conversation_id: int, data: ConversationUpdate) -> Optional[Any]:
        if not self._db_ok():
            c = _mem.get_conv(conversation_id)
            if not c: return None
            if data.title is not None: c["title"] = data.title
            if data.meta  is not None: c["meta"]  = data.meta
            c["updated_at"] = _now()
            return c
        conv = self.get_conversation(conversation_id)
        if not conv: return None
        if data.title is not None: conv.title = data.title
        if data.meta  is not None: conv.meta  = data.meta
        conv.updated_at = _now()
        self.db.commit()
        self.db.refresh(conv)
        return conv

    def delete_conversation(self, conversation_id: int) -> bool:
        if not self._db_ok():
            if conversation_id not in _mem._convs: return False
            del _mem._convs[conversation_id]
            return True
        conv = self.get_conversation(conversation_id)
        if not conv: return False
        self.db.delete(conv)
        self.db.commit()
        return True

    def get_messages(self, conversation_id: int) -> List[Any]:
        if not self._db_ok():
            rows = [m for m in _mem._msgs.values()
                    if m["conversation_id"] == conversation_id]
            return sorted(rows, key=lambda m: m["id"])
        return (
            self.db.execute(
                select(AgentMessage)
                .where(AgentMessage.conversation_id == conversation_id)
                .order_by(AgentMessage.id)
            )
            .scalars()
            .all()
        )

    # -- Chat ----------------------------------------------------------------

    def chat(self, message: str, conversation_id: Optional[int]) -> Dict[str, Any]:
        """Run the agent orchestrator and persist messages (DB or memory fallback)."""
        from app.agent.orchestrator import run as orchestrator_run

        db_ok = self._db_ok()

        # ── Get / create conversation ────────────────────────────────────────
        if db_ok:
            if conversation_id:
                conv = self.db.get(AgentConversation, conversation_id)
                if not conv:
                    conv = AgentConversation(title=message[:60])
                    self.db.add(conv)
                    self.db.flush()
            else:
                conv = AgentConversation(title=message[:60])
                self.db.add(conv)
                self.db.flush()
            conv_id = conv.id
        else:
            if conversation_id:
                mem_conv = _mem.get_conv(conversation_id)
                if not mem_conv:
                    mem_conv = _mem.new_conv(message[:60])
            else:
                mem_conv = _mem.new_conv(message[:60])
            conv_id = mem_conv["id"]

        # ── Persist user message ─────────────────────────────────────────────
        if db_ok:
            self.db.add(AgentMessage(conversation_id=conv_id, role="user", content=message))
            self.db.flush()
        else:
            _mem.add_msg(conv_id, "user", message)

        # ── Build history ────────────────────────────────────────────────────
        if db_ok:
            history_rows = (
                self.db.execute(
                    select(AgentMessage)
                    .where(AgentMessage.conversation_id == conv_id)
                    .order_by(AgentMessage.id.desc())
                    .limit(10)
                )
                .scalars()
                .all()
            )
            history = [{"role": m.role, "content": m.content}
                       for m in reversed(history_rows)]
        else:
            rows = _mem.get_msgs(conv_id, limit=10)
            history = [{"role": m["role"], "content": m["content"]} for m in rows]

        # ── Run orchestrator ─────────────────────────────────────────────────
        resp = orchestrator_run(message=message, history=history)

        # ── Persist assistant message ────────────────────────────────────────
        if db_ok:
            asst_msg = AgentMessage(
                conversation_id=conv_id,
                role="assistant",
                content=resp.content,
                intent=resp.intent,
                tool_calls=resp.tool_calls,
                context_snapshot={"critic": resp.critic},
            )
            self.db.add(asst_msg)
            if hasattr(conv, "updated_at"):
                conv.updated_at = _now()
            self.db.commit()
            self.db.refresh(asst_msg)
            msg_id = asst_msg.id
        else:
            mem_msg = _mem.add_msg(
                conv_id, "assistant", resp.content,
                intent=resp.intent, tool_calls=resp.tool_calls,
                ctx={"critic": resp.critic},
            )
            _mem.touch_conv(conv_id)
            msg_id = mem_msg["id"]

        return {
            "conversation_id": conv_id,
            "message_id": msg_id,
            "content": resp.content,
            "intent": resp.intent,
            "tool_calls": resp.tool_calls,
            "critic": resp.critic,
            "needs_confirm": resp.needs_confirm,
        }

    # -- Monitoring tasks ----------------------------------------------------

    def list_monitoring_tasks(self, status: Optional[str] = None) -> List[AgentMonitoringTask]:
        q = select(AgentMonitoringTask).order_by(AgentMonitoringTask.id.desc())
        if status:
            q = q.where(AgentMonitoringTask.status == status)
        return self.db.execute(q).scalars().all()

    def get_monitoring_task(self, task_id: int) -> Optional[AgentMonitoringTask]:
        return self.db.get(AgentMonitoringTask, task_id)

    def create_monitoring_task(self, data: MonitoringTaskCreate) -> AgentMonitoringTask:
        task = AgentMonitoringTask(
            symbol=data.symbol.upper(),
            condition_type=data.condition_type,
            condition_params=data.condition_params,
            status="active",
            note=data.note,
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def update_monitoring_task(
        self, task_id: int, data: MonitoringTaskUpdate
    ) -> Optional[AgentMonitoringTask]:
        task = self.get_monitoring_task(task_id)
        if not task:
            return None
        if data.status is not None:
            task.status = data.status
        if data.note is not None:
            task.note = data.note
        if data.condition_params is not None:
            task.condition_params = data.condition_params
        self.db.commit()
        self.db.refresh(task)
        return task

    def delete_monitoring_task(self, task_id: int) -> bool:
        task = self.get_monitoring_task(task_id)
        if not task:
            return False
        self.db.delete(task)
        self.db.commit()
        return True
