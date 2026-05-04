"""
state_machine.py — State Design Pattern (GoF) for WorkItem lifecycle management.

Design Pattern: STATE PATTERN
─────────────────────────────
This module implements a State Design Pattern variant to enforce strict, linear
state transitions on incident WorkItems. Each state (OPEN, INVESTIGATING,
RESOLVED, CLOSED) defines its own set of valid transitions, and illegal
transitions are rejected with clear error messages.

Valid Transition Graph:
  OPEN  ──►  INVESTIGATING  ──►  RESOLVED  ──►  CLOSED
                                                  ▲
                                          (requires valid RCA)

Why State Pattern?
  - Each state has distinct behaviour: CLOSED triggers MTTR calculation,
    RESOLVED→CLOSED enforces mandatory RCA validation.
  - The transition map (`_VALID_TRANSITIONS`) acts as the state definition,
    making it trivial to add intermediate states (e.g., ESCALATED) later.
  - Centralised validation prevents race conditions where concurrent requests
    could skip lifecycle steps.
  - Separation of concerns: the API layer only requests a transition; this
    module decides whether it is permitted (Single Responsibility Principle).

Key functions:
  transition_work_item()   — validate and apply a state change
  _validate_rca_for_close() — guard that enforces mandatory RCA before CLOSED
"""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.mttr import calculate_mttr

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------


class InvalidTransitionError(Exception):
    """Raised when a requested state transition is not permitted."""


class RCARequiredError(Exception):
    """Raised when attempting to CLOSE an incident without a valid RCA."""


# ---------------------------------------------------------------------------
# Valid transition map — source state → allowed target states
# ---------------------------------------------------------------------------

_VALID_TRANSITIONS: dict[str, list[str]] = {
    "OPEN": ["INVESTIGATING"],
    "INVESTIGATING": ["RESOLVED"],
    "RESOLVED": ["CLOSED"],
    "CLOSED": [],  # Terminal state — no further transitions
}

# Minimum lengths for RCA fields (mirrors Pydantic schema)
_RCA_MIN_LENGTHS: dict[str, int] = {
    "root_cause_detail": 20,
    "fix_applied": 10,
    "prevention_steps": 10,
}


# ---------------------------------------------------------------------------
# State machine
# ---------------------------------------------------------------------------


async def transition_work_item(
    work_item_id: uuid.UUID,
    new_status: str,
    db: AsyncSession,
) -> object:
    """
    Validate and apply a state transition for the given work item.

    Valid transitions:
        OPEN → INVESTIGATING → RESOLVED → CLOSED

    The RESOLVED → CLOSED transition additionally requires a complete RCA.
    On close: MTTR is calculated and persisted.

    Args:
        work_item_id: UUID of the WorkItem to transition.
        new_status:   Target status string.
        db:           Async SQLAlchemy session.

    Returns:
        Updated WorkItem ORM instance.

    Raises:
        InvalidTransitionError: If the transition is not permitted.
        RCARequiredError:       If closing without a valid RCA.
        ValueError:             If the work item is not found.
    """
    # Deferred import to prevent circular dependency
    from app.models.work_item import WorkItem
    from app.models.rca import RCA

    # Fetch work item
    result = await db.execute(select(WorkItem).where(WorkItem.id == work_item_id))
    work_item = result.scalar_one_or_none()

    if work_item is None:
        raise ValueError(f"WorkItem {work_item_id} not found.")

    current_status = work_item.status
    allowed_targets = _VALID_TRANSITIONS.get(current_status, [])

    if new_status not in allowed_targets:
        raise InvalidTransitionError(
            f"Transition from '{current_status}' to '{new_status}' is not allowed. "
            f"Valid transitions from '{current_status}': {allowed_targets or ['none (terminal state)']}"
        )

    # ── Special handling: RESOLVED → CLOSED requires a complete RCA ──────────
    if new_status == "CLOSED":
        await _validate_rca_for_close(work_item_id, db, RCA)

        # Set end time and compute MTTR
        now = datetime.now(timezone.utc)
        work_item.end_time = now

        # Ensure start_time is timezone-aware for subtraction
        start = work_item.start_time
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)

        work_item.mttr_minutes = calculate_mttr(start, now)
        logger.info(
            "WorkItem %s closed — MTTR: %.2f minutes",
            work_item_id,
            work_item.mttr_minutes,
        )

    # Apply new status
    work_item.status = new_status
    work_item.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(work_item)

    logger.info(
        "WorkItem %s transitioned: %s → %s", work_item_id, current_status, new_status
    )
    return work_item


async def _validate_rca_for_close(
    work_item_id: uuid.UUID,
    db: AsyncSession,
    rca_model: type,
) -> None:
    """
    Verify that a complete, valid RCA exists before permitting CLOSED status.

    Args:
        work_item_id: UUID of the work item being closed.
        db:           Async SQLAlchemy session.
        rca_model:    RCA ORM class (injected to avoid circular imports).

    Raises:
        RCARequiredError: If RCA is missing or has incomplete fields.
    """
    result = await db.execute(
        select(rca_model).where(rca_model.work_item_id == work_item_id)
    )
    rca = result.scalar_one_or_none()

    if rca is None:
        raise RCARequiredError("Cannot close incident: RCA is missing.")

    # Check each required field meets minimum length
    missing_fields: list[str] = []
    for field_name, min_len in _RCA_MIN_LENGTHS.items():
        value: str = getattr(rca, field_name, "") or ""
        if len(value.strip()) < min_len:
            missing_fields.append(
                f"{field_name} (min {min_len} chars, got {len(value.strip())})"
            )

    if missing_fields:
        raise RCARequiredError(
            f"Cannot close incident. Incomplete RCA fields: {missing_fields}"
        )
