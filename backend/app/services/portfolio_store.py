"""Persistence backends for the portfolio service.

Two stores behind one interface. MemoryStore keeps the aggregate in process —
used for tests and as an honest, clearly-ephemeral fallback when no database is
configured. SqlStore persists to PostgreSQL via the Phase 8 models, writing each
multi-row operation inside one transaction so a half-applied trade can never
corrupt the ledger. The pure engine (app.portfolio) never sees either store.

The interface is coarse and append-only: the service runs a pure operation that
mutates a TradePosition and yields ledger entries, then calls save_* to persist
the whole position plus the new ledger rows and the lifecycle event. Idempotency
keys make every write safe to retry: a duplicate fill or ledger row is dropped.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from app.core.logging import get_logger
from app.portfolio.ledger import LedgerEntry
from app.portfolio.lifecycle import TransitionRecord
from app.portfolio.money import D, ZERO
from app.portfolio.position import EntryFill, ExitFill, TradePosition

logger = get_logger(__name__)


@dataclass
class Aggregate:
    portfolio_id: int
    name: str
    initial_capital: object
    positions: Dict[int, TradePosition]
    ledger: List[LedgerEntry]


class MemoryStore:
    """Process-local, ephemeral. The single source of truth within one run."""

    persistent = False

    def __init__(self) -> None:
        self._name = "My Portfolio"
        self._initial_capital = ZERO
        self._positions: Dict[int, TradePosition] = {}
        self._ledger: List[LedgerEntry] = []
        self._events: Dict[int, List[TransitionRecord]] = {}
        self._stop_hist: Dict[int, List[dict]] = {}
        self._target_hist: Dict[int, List[dict]] = {}
        self._journal: Dict[int, dict] = {}
        self._snapshots: Dict[str, dict] = {}
        self._seq = 0

    def load(self) -> Aggregate:
        return Aggregate(1, self._name, self._initial_capital, dict(self._positions), list(self._ledger))

    def _append_ledger(self, entries: List[LedgerEntry]) -> None:
        keys = {e.idempotency_key for e in self._ledger}
        for e in entries:
            if e.idempotency_key not in keys:
                self._ledger.append(e)
                keys.add(e.idempotency_key)

    def save_new_position(self, pos: TradePosition, ledger: List[LedgerEntry],
                          transition: Optional[TransitionRecord]) -> int:
        self._seq += 1
        pos.position_id = self._seq
        self._positions[pos.position_id] = pos
        self._events[pos.position_id] = []
        self._stop_hist[pos.position_id] = []
        self._target_hist[pos.position_id] = []
        self._append_ledger(ledger)
        if transition:
            self._events[pos.position_id].append(transition)
        return pos.position_id

    def save_position(self, pos: TradePosition, ledger: List[LedgerEntry],
                      transition: Optional[TransitionRecord]) -> None:
        self._positions[pos.position_id] = pos
        self._append_ledger(ledger)
        if transition:
            self._events.setdefault(pos.position_id, []).append(transition)

    def append_cash(self, ledger: List[LedgerEntry]) -> None:
        self._append_ledger(ledger)

    def add_stop_history(self, pos_id: int, record: dict) -> None:
        self._stop_hist.setdefault(pos_id, []).append(record)

    def add_target_history(self, pos_id: int, record: dict) -> None:
        self._target_hist.setdefault(pos_id, []).append(record)

    def upsert_journal(self, pos_id: int, fields: dict) -> None:
        self._journal[pos_id] = {**self._journal.get(pos_id, {}), **fields}

    def get_journal(self, pos_id: int) -> dict:
        return self._journal.get(pos_id, {})

    def events(self, pos_id: int) -> List[dict]:
        return [dict(previous=e.previous, new=e.new, at=e.at, reason=e.reason,
                     related_transaction=e.related_transaction, price=e.price)
                for e in self._events.get(pos_id, [])]

    def stop_history(self, pos_id: int) -> List[dict]:
        return list(self._stop_hist.get(pos_id, []))

    def target_history(self, pos_id: int) -> List[dict]:
        return list(self._target_hist.get(pos_id, []))

    def save_snapshot(self, snap: dict) -> None:
        self._snapshots[str(snap["at"])] = snap

    def snapshots(self) -> List[dict]:
        return [self._snapshots[k] for k in sorted(self._snapshots)]

    def set_initial_capital(self, amount) -> None:
        self._initial_capital = D(amount)


class SqlStore:
    """PostgreSQL-backed store. Each save_* runs in one transaction."""

    persistent = True

    def __init__(self, session_factory) -> None:
        self._sf = session_factory

    # -- reconstruction -----------------------------------------------------
    def _to_position(self, rec) -> TradePosition:
        pos = TradePosition(
            symbol=rec.symbol, exchange=rec.exchange, name=rec.name, sector=rec.sector,
            direction=rec.direction, status=rec.status,
            original_stop=rec.original_stop, stop_loss=rec.stop_loss,
            original_target1=rec.original_target1, original_target2=rec.original_target2,
            target1=rec.target1, target2=rec.target2,
            opened_at=rec.opened_at, last_updated=rec.last_updated,
            source=rec.source, plan_ref=rec.plan_ref, thesis=rec.thesis,
            entry_rationale=rec.entry_rationale, setup_type=rec.setup_type, notes=rec.notes,
            position_id=rec.id,
        )
        pos.entries = [
            EntryFill(quantity=e.quantity, price=e.price, at=e.at, charges=e.charges,
                      idempotency_key=e.idempotency_key, note=e.note)
            for e in sorted(rec.entries, key=lambda x: x.at)
        ]
        pos.exits = [
            ExitFill(quantity=x.quantity, price=x.price, at=x.at, charges=x.charges,
                     reason=x.reason, idempotency_key=x.idempotency_key, note=x.note)
            for x in sorted(rec.exits, key=lambda x: x.at)
        ]
        return pos

    def _portfolio_row(self, session):
        from app.models.portfolio import Portfolio

        row = session.query(Portfolio).filter(Portfolio.is_active.is_(True)).first()
        if row is None:
            row = Portfolio(name="My Portfolio", is_active=True)
            session.add(row)
            session.flush()
        return row

    def load(self) -> Aggregate:
        from app.models.portfolio import PortfolioLedgerEntry, TradePositionRecord

        with self._sf() as session:
            pf = self._portfolio_row(session)
            positions = {
                r.id: self._to_position(r)
                for r in session.query(TradePositionRecord)
                .filter(TradePositionRecord.portfolio_id == pf.id).all()
            }
            ledger = [
                LedgerEntry(kind=l.kind, amount=l.amount, at=l.at,
                            idempotency_key=l.idempotency_key, position_id=l.position_id,
                            symbol=l.symbol, reason=l.reason, note=l.note, meta=l.meta or {})
                for l in session.query(PortfolioLedgerEntry)
                .filter(PortfolioLedgerEntry.portfolio_id == pf.id)
                .order_by(PortfolioLedgerEntry.at, PortfolioLedgerEntry.id).all()
            ]
            return Aggregate(pf.id, pf.name, pf.initial_capital, positions, ledger)

    # -- writers ------------------------------------------------------------
    def _write_ledger(self, session, pf_id, entries: List[LedgerEntry]) -> None:
        from app.models.portfolio import PortfolioLedgerEntry

        existing = {
            k for (k,) in session.query(PortfolioLedgerEntry.idempotency_key)
            .filter(PortfolioLedgerEntry.portfolio_id == pf_id).all()
        }
        for e in entries:
            if e.idempotency_key in existing:
                continue
            session.add(PortfolioLedgerEntry(
                portfolio_id=pf_id, kind=e.kind, amount=e.amount, at=e.at,
                idempotency_key=e.idempotency_key, position_id=e.position_id,
                symbol=e.symbol, reason=e.reason, note=e.note, meta=e.meta or {}))
            existing.add(e.idempotency_key)

    def _sync_fills(self, session, rec, pos: TradePosition) -> None:
        from app.models.portfolio import TradeEntryRecord, TradeExitRecord

        have_e = {e.idempotency_key for e in rec.entries}
        for f in pos.entries:
            if f.idempotency_key and f.idempotency_key in have_e:
                continue
            session.add(TradeEntryRecord(
                position_id=rec.id, quantity=f.quantity, price=f.price,
                charges=f.charges, at=f.at, idempotency_key=f.idempotency_key, note=f.note))
            have_e.add(f.idempotency_key)
        have_x = {x.idempotency_key for x in rec.exits}
        for f in pos.exits:
            if f.idempotency_key and f.idempotency_key in have_x:
                continue
            session.add(TradeExitRecord(
                position_id=rec.id, quantity=f.quantity, price=f.price, charges=f.charges,
                reason=f.reason, at=f.at, idempotency_key=f.idempotency_key, note=f.note))
            have_x.add(f.idempotency_key)

    def _apply_scalars(self, rec, pos: TradePosition) -> None:
        rec.status = pos.status
        rec.stop_loss = pos.stop_loss
        rec.original_stop = pos.original_stop
        rec.target1, rec.target2 = pos.target1, pos.target2
        rec.original_target1, rec.original_target2 = pos.original_target1, pos.original_target2
        rec.last_updated = pos.last_updated
        rec.notes = pos.notes
        rec.thesis = pos.thesis
        rec.entry_rationale = pos.entry_rationale
        rec.setup_type = pos.setup_type

    def _event(self, session, pos_id, tr: Optional[TransitionRecord]) -> None:
        from app.models.portfolio import TradeEventRecord

        if tr is None:
            return
        session.add(TradeEventRecord(
            position_id=pos_id, previous=tr.previous, new=tr.new, at=tr.at,
            reason=tr.reason, related_transaction=tr.related_transaction, price=tr.price))

    def save_new_position(self, pos: TradePosition, ledger, transition) -> int:
        from app.models.portfolio import TradePositionRecord

        with self._sf() as session:
            pf = self._portfolio_row(session)
            rec = TradePositionRecord(
                portfolio_id=pf.id, symbol=pos.symbol, exchange=pos.exchange, name=pos.name,
                sector=pos.sector, direction=pos.direction, status=pos.status,
                original_stop=pos.original_stop, stop_loss=pos.stop_loss,
                original_target1=pos.original_target1, original_target2=pos.original_target2,
                target1=pos.target1, target2=pos.target2, source=pos.source, plan_ref=pos.plan_ref,
                thesis=pos.thesis, entry_rationale=pos.entry_rationale, setup_type=pos.setup_type,
                notes=pos.notes, opened_at=pos.opened_at, last_updated=pos.last_updated)
            session.add(rec)
            session.flush()
            pos.position_id = rec.id
            self._sync_fills(session, rec, pos)
            for e in ledger:
                e_pid = rec.id if e.position_id is None and e.kind in ("TRADE_ENTRY", "CHARGE") else e.position_id
                object.__setattr__(e, "position_id", e_pid)
            self._write_ledger(session, pf.id, ledger)
            self._event(session, rec.id, transition)
            session.commit()
            return rec.id

    def save_position(self, pos: TradePosition, ledger, transition) -> None:
        from app.models.portfolio import TradePositionRecord

        with self._sf() as session:
            pf = self._portfolio_row(session)
            rec = session.get(TradePositionRecord, pos.position_id)
            if rec is None:
                raise ValueError(f"position {pos.position_id} not found")
            self._sync_fills(session, rec, pos)
            self._apply_scalars(rec, pos)
            self._write_ledger(session, pf.id, ledger)
            self._event(session, rec.id, transition)
            session.commit()

    def append_cash(self, ledger) -> None:
        with self._sf() as session:
            pf = self._portfolio_row(session)
            self._write_ledger(session, pf.id, ledger)
            session.commit()

    def add_stop_history(self, pos_id: int, record: dict) -> None:
        from app.models.portfolio import StopHistoryRecord

        with self._sf() as session:
            session.add(StopHistoryRecord(position_id=pos_id, **record))
            session.commit()

    def add_target_history(self, pos_id: int, record: dict) -> None:
        from app.models.portfolio import TargetHistoryRecord

        with self._sf() as session:
            session.add(TargetHistoryRecord(position_id=pos_id, **record))
            session.commit()

    def upsert_journal(self, pos_id: int, fields: dict) -> None:
        from app.models.portfolio import TradeJournalRecord

        with self._sf() as session:
            row = session.query(TradeJournalRecord).filter(
                TradeJournalRecord.position_id == pos_id).first()
            if row is None:
                row = TradeJournalRecord(position_id=pos_id)
                session.add(row)
            for k, v in fields.items():
                setattr(row, k, v)
            session.commit()

    def get_journal(self, pos_id: int) -> dict:
        from app.models.portfolio import TradeJournalRecord

        with self._sf() as session:
            row = session.query(TradeJournalRecord).filter(
                TradeJournalRecord.position_id == pos_id).first()
            if row is None:
                return {}
            return {
                "thesis": row.thesis, "entry_reason": row.entry_reason,
                "exit_rationale": row.exit_rationale, "strategy": row.strategy,
                "setup_type": row.setup_type, "market_conditions": row.market_conditions,
                "mistakes": row.mistakes, "lessons": row.lessons,
                "emotional_notes": row.emotional_notes, "tags": row.tags or [],
            }

    def events(self, pos_id: int) -> List[dict]:
        from app.models.portfolio import TradeEventRecord

        with self._sf() as session:
            return [
                {"previous": e.previous, "new": e.new, "at": e.at, "reason": e.reason,
                 "related_transaction": e.related_transaction, "price": e.price}
                for e in session.query(TradeEventRecord)
                .filter(TradeEventRecord.position_id == pos_id)
                .order_by(TradeEventRecord.at, TradeEventRecord.id).all()
            ]

    def stop_history(self, pos_id: int) -> List[dict]:
        from app.models.portfolio import StopHistoryRecord

        with self._sf() as session:
            return [
                {"previous_level": s.previous_level, "new_level": s.new_level, "at": s.at,
                 "reason": s.reason, "source": s.source}
                for s in session.query(StopHistoryRecord)
                .filter(StopHistoryRecord.position_id == pos_id)
                .order_by(StopHistoryRecord.at).all()
            ]

    def target_history(self, pos_id: int) -> List[dict]:
        from app.models.portfolio import TargetHistoryRecord

        with self._sf() as session:
            return [
                {"label": t.label, "previous_level": t.previous_level, "new_level": t.new_level,
                 "at": t.at, "reason": t.reason, "source": t.source}
                for t in session.query(TargetHistoryRecord)
                .filter(TargetHistoryRecord.position_id == pos_id)
                .order_by(TargetHistoryRecord.at).all()
            ]

    def save_snapshot(self, snap: dict) -> None:
        from app.models.portfolio import PortfolioSnapshotRecord

        with self._sf() as session:
            pf = self._portfolio_row(session)
            row = session.query(PortfolioSnapshotRecord).filter(
                PortfolioSnapshotRecord.portfolio_id == pf.id,
                PortfolioSnapshotRecord.at == snap["at"]).first()
            if row is None:
                row = PortfolioSnapshotRecord(portfolio_id=pf.id, at=snap["at"])
                session.add(row)
            for k in ("equity", "cash", "invested", "realized_pnl", "unrealized_pnl", "meta"):
                if k in snap:
                    setattr(row, k, snap[k])
            session.commit()

    def snapshots(self) -> List[dict]:
        from app.models.portfolio import PortfolioSnapshotRecord

        with self._sf() as session:
            pf = self._portfolio_row(session)
            return [
                {"at": s.at, "equity": s.equity, "cash": s.cash, "invested": s.invested,
                 "realized_pnl": s.realized_pnl, "unrealized_pnl": s.unrealized_pnl}
                for s in session.query(PortfolioSnapshotRecord)
                .filter(PortfolioSnapshotRecord.portfolio_id == pf.id)
                .order_by(PortfolioSnapshotRecord.at).all()
            ]

    def set_initial_capital(self, amount) -> None:
        from app.models.portfolio import Portfolio

        with self._sf() as session:
            pf = self._portfolio_row(session)
            pf.initial_capital = amount
            session.commit()
