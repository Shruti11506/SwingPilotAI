"""Trade lifecycle state machine (section 5).

States and the only transitions allowed between them. Every transition is
validated; a CLOSED trade cannot be reopened or mutated as if it were live
without an explicit, supported operation. The transition history is recorded by
the caller (service) using TransitionRecord, so the reason for every state
change is auditable.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple

PLANNED = "PLANNED"
OPEN = "OPEN"
PARTIALLY_EXITED = "PARTIALLY_EXITED"
TARGET_REACHED = "TARGET_REACHED"
STOP_TRIGGERED = "STOP_TRIGGERED"
CLOSED = "CLOSED"
CANCELLED = "CANCELLED"
INVALIDATED = "INVALIDATED"

STATES = (
    PLANNED, OPEN, PARTIALLY_EXITED, TARGET_REACHED, STOP_TRIGGERED,
    CLOSED, CANCELLED, INVALIDATED,
)

#: A position in one of these states is no longer live; it holds no quantity.
TERMINAL = frozenset({CLOSED, CANCELLED, INVALIDATED})
#: States in which the position holds shares and can be exited / adjusted.
ACTIVE = frozenset({OPEN, PARTIALLY_EXITED, TARGET_REACHED, STOP_TRIGGERED})

#: Allowed transitions. TARGET_REACHED / STOP_TRIGGERED are interim markers that
#: still carry shares (a target hit may be a partial), so they can move on to a
#: further exit, back to PARTIALLY_EXITED, or to CLOSED.
ALLOWED: Dict[str, frozenset] = {
    PLANNED: frozenset({OPEN, CANCELLED, INVALIDATED}),
    OPEN: frozenset({PARTIALLY_EXITED, TARGET_REACHED, STOP_TRIGGERED, CLOSED, INVALIDATED}),
    PARTIALLY_EXITED: frozenset({PARTIALLY_EXITED, TARGET_REACHED, STOP_TRIGGERED, CLOSED, INVALIDATED}),
    TARGET_REACHED: frozenset({PARTIALLY_EXITED, STOP_TRIGGERED, TARGET_REACHED, CLOSED}),
    STOP_TRIGGERED: frozenset({PARTIALLY_EXITED, TARGET_REACHED, STOP_TRIGGERED, CLOSED}),
    CLOSED: frozenset(),
    CANCELLED: frozenset(),
    INVALIDATED: frozenset(),
}


@dataclass(frozen=True)
class TransitionRecord:
    """One auditable state change."""

    previous: str
    new: str
    at: datetime
    reason: str = ""
    related_transaction: Optional[str] = None
    price: Optional[float] = None


def can_transition(current: str, target: str) -> bool:
    if current not in STATES or target not in STATES:
        return False
    return target in ALLOWED.get(current, frozenset())


def validate_transition(current: str, target: str) -> Tuple[bool, str]:
    """(ok, reason). A refused transition names why, for the API to report."""
    if current not in STATES:
        return False, f"unknown current state {current!r}"
    if target not in STATES:
        return False, f"unknown target state {target!r}"
    if current in TERMINAL:
        return False, f"{current} is terminal; the trade cannot change state again"
    if target not in ALLOWED[current]:
        return False, f"{current} -> {target} is not a permitted transition"
    return True, ""
