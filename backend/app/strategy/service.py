"""Strategy CRUD service — Phase 9.

All DB operations for Strategy and StrategyRule records.
Never touches the portfolio/ledger/trade_positions tables.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.strategy_lab import Strategy, StrategyRule
from app.strategy.templates import TEMPLATES


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strategy_to_dict(s: Strategy) -> Dict[str, Any]:
    return {
        "id": s.id,
        "name": s.name,
        "description": s.description,
        "template_key": s.template_key,
        "direction": s.direction,
        "entry_logic": s.entry_logic,
        "exit_logic": s.exit_logic,
        "is_active": s.is_active,
        "created_at": s.created_at.isoformat(),
        "updated_at": s.updated_at.isoformat() if s.updated_at else None,
        "rules": [_rule_to_dict(r) for r in (s.rules or [])],
    }


def _rule_to_dict(r: StrategyRule) -> Dict[str, Any]:
    return {
        "id": r.id,
        "strategy_id": r.strategy_id,
        "rule_type": r.rule_type,
        "seq": r.seq,
        "left_indicator": r.left_indicator,
        "left_params": r.left_params,
        "operator": r.operator,
        "right_type": r.right_type,
        "right_value": float(r.right_value) if r.right_value is not None else None,
        "right_indicator": r.right_indicator,
        "right_params": r.right_params,
        "label": r.label,
    }


# ---------------------------------------------------------------------------
# List / get
# ---------------------------------------------------------------------------

def list_strategies(
    db: Session,
    active_only: bool = True,
) -> List[Dict[str, Any]]:
    stmt = (
        select(Strategy)
        .options(selectinload(Strategy.rules))
        .order_by(Strategy.name)
    )
    if active_only:
        stmt = stmt.where(Strategy.is_active.is_(True))
    result = db.execute(stmt)
    return [_strategy_to_dict(s) for s in result.scalars().all()]


def get_strategy(db: Session, strategy_id: int) -> Optional[Dict[str, Any]]:
    stmt = (
        select(Strategy)
        .where(Strategy.id == strategy_id)
        .options(selectinload(Strategy.rules))
    )
    result = db.execute(stmt)
    s = result.scalar_one_or_none()
    return _strategy_to_dict(s) if s else None


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def create_strategy(
    db: Session,
    name: str,
    description: str = "",
    direction: str = "long",
    entry_logic: str = "AND",
    exit_logic: str = "OR",
    rules: Optional[List[Dict[str, Any]]] = None,
    template_key: Optional[str] = None,
) -> Dict[str, Any]:
    strategy = Strategy(
        name=name,
        description=description,
        direction=direction,
        entry_logic=entry_logic,
        exit_logic=exit_logic,
        template_key=template_key,
    )
    db.add(strategy)
    db.flush()  # get strategy.id before adding rules

    for i, rule_data in enumerate(rules or []):
        rule = StrategyRule(
            strategy_id=strategy.id,
            rule_type=rule_data.get("rule_type", "entry"),
            seq=rule_data.get("seq", i),
            left_indicator=rule_data.get("left_indicator", ""),
            left_params=rule_data.get("left_params", {}),
            operator=rule_data.get("operator", ">"),
            right_type=rule_data.get("right_type", "value"),
            right_value=rule_data.get("right_value"),
            right_indicator=rule_data.get("right_indicator"),
            right_params=rule_data.get("right_params", {}),
            label=rule_data.get("label", ""),
        )
        db.add(rule)

    db.commit()
    db.refresh(strategy)
    return get_strategy(db, strategy.id)


def create_from_template(
    db: Session,
    template_key: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
) -> Dict[str, Any]:
    tpl = TEMPLATES.get(template_key)
    if not tpl:
        raise ValueError(f"Unknown template key: {template_key!r}")
    return create_strategy(
        db,
        name=name or tpl["name"],
        description=description or tpl.get("description", ""),
        direction=tpl.get("direction", "long"),
        entry_logic=tpl.get("entry_logic", "AND"),
        exit_logic=tpl.get("exit_logic", "OR"),
        rules=tpl.get("rules", []),
        template_key=template_key,
    )


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

def update_strategy(
    db: Session,
    strategy_id: int,
    updates: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    result = db.execute(select(Strategy).where(Strategy.id == strategy_id))
    strategy = result.scalar_one_or_none()
    if not strategy:
        return None

    for field in ("name", "description", "direction", "entry_logic", "exit_logic"):
        if field in updates:
            setattr(strategy, field, updates[field])
    strategy.updated_at = datetime.now(timezone.utc)

    if "rules" in updates:
        # Replace all rules
        db.execute(
            StrategyRule.__table__.delete().where(StrategyRule.strategy_id == strategy_id)
        )
        for i, rule_data in enumerate(updates["rules"]):
            rule = StrategyRule(
                strategy_id=strategy_id,
                rule_type=rule_data.get("rule_type", "entry"),
                seq=rule_data.get("seq", i),
                left_indicator=rule_data.get("left_indicator", ""),
                left_params=rule_data.get("left_params", {}),
                operator=rule_data.get("operator", ">"),
                right_type=rule_data.get("right_type", "value"),
                right_value=rule_data.get("right_value"),
                right_indicator=rule_data.get("right_indicator"),
                right_params=rule_data.get("right_params", {}),
                label=rule_data.get("label", ""),
            )
            db.add(rule)

    db.commit()
    return get_strategy(db, strategy_id)


# ---------------------------------------------------------------------------
# Delete (soft)
# ---------------------------------------------------------------------------

def delete_strategy(db: Session, strategy_id: int) -> bool:
    result = db.execute(select(Strategy).where(Strategy.id == strategy_id))
    strategy = result.scalar_one_or_none()
    if not strategy:
        return False
    strategy.is_active = False
    strategy.updated_at = datetime.now(timezone.utc)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------

def list_templates() -> List[Dict[str, Any]]:
    return [
        {
            "key": k,
            "name": v["name"],
            "description": v.get("description", ""),
            "direction": v.get("direction", "long"),
            "rule_count": len(v.get("rules", [])),
        }
        for k, v in TEMPLATES.items()
    ]
