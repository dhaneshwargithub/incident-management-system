"""
incidents.py — CRUD and lifecycle endpoints for incident work items.
Implements Redis caching, MongoDB signal fetching, state transitions, and RCA submission.
"""

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.redis_client import cache_get, cache_set, get_redis
from app.models.rca import RCA
from app.models.work_item import WorkItem
from app.schemas.rca import RCACreate
from app.schemas.work_item import (
    WorkItemListResponse,
    WorkItemResponse,
    WorkItemStatusUpdate,
)
from app.services.state_machine import (
    InvalidTransitionError,
    RCARequiredError,
    transition_work_item,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Incidents"])

# ---------------------------------------------------------------------------
# Severity sort key — P0 comes first in lists
# ---------------------------------------------------------------------------

_SEVERITY_ORDER: dict[str, int] = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}


def _severity_key(item: Any) -> tuple[int, datetime]:
    """Return a tuple used to sort incidents by severity then start_time."""
    return (_SEVERITY_ORDER.get(item.severity, 99), item.start_time)


# ---------------------------------------------------------------------------
# GET /incidents — list all incidents (Redis cache → PostgreSQL fallback)
# ---------------------------------------------------------------------------


@router.get(
    "/incidents",
    response_model=list[WorkItemListResponse],
    summary="List all incidents",
)
async def list_incidents(db: AsyncSession = Depends(get_db)) -> list[WorkItemListResponse]:
    """
    Return a list of all work items, sorted by severity (P0 first) then start_time.

    Cache strategy:
      - HIT:  Return cached JSON list from Redis (TTL = 30 s).
      - MISS: Query PostgreSQL, populate cache, return results.
    """
    cache_key = "dashboard:incidents:list"

    # ── Cache HIT ─────────────────────────────────────────────────────────────
    cached = await cache_get(cache_key)
    if cached is not None:
        logger.debug("Cache HIT for %s", cache_key)
        return [WorkItemListResponse(**item) for item in cached]

    # ── Cache MISS — query DB ─────────────────────────────────────────────────
    logger.debug("Cache MISS for %s — querying PostgreSQL", cache_key)
    result = await db.execute(select(WorkItem))
    work_items = result.scalars().all()

    sorted_items = sorted(work_items, key=_severity_key)
    response = [WorkItemListResponse.model_validate(wi) for wi in sorted_items]

    # Populate cache (TTL = 30 seconds)
    await cache_set(cache_key, [r.model_dump(mode="json") for r in response], ttl=30)

    return response


# ---------------------------------------------------------------------------
# GET /incidents/{incident_id} — full detail including signals and RCA
# ---------------------------------------------------------------------------


@router.get(
    "/incidents/{incident_id}",
    summary="Get incident details with signals and RCA",
)
async def get_incident(
    incident_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Return full incident detail:
      - WorkItem from PostgreSQL
      - All raw signals from MongoDB (by work_item_id)
      - RCA from PostgreSQL (if submitted)
    """
    # ── WorkItem from PostgreSQL ──────────────────────────────────────────────
    result = await db.execute(select(WorkItem).where(WorkItem.id == incident_id))
    work_item = result.scalar_one_or_none()
    if work_item is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found.")

    # ── Raw signals from MongoDB ──────────────────────────────────────────────
    signals: list[dict] = []
    try:
        from app.core.mongo import get_signals_collection

        collection = get_signals_collection()
        cursor = collection.find({"work_item_id": str(incident_id)})
        async for doc in cursor:
            doc.pop("_id", None)  # Remove MongoDB ObjectId — not JSON serialisable
            signals.append(doc)
    except Exception as exc:
        logger.error("Failed to fetch signals from MongoDB for %s: %s", incident_id, exc)

    # ── RCA from PostgreSQL ───────────────────────────────────────────────────
    rca_result = await db.execute(select(RCA).where(RCA.work_item_id == incident_id))
    rca = rca_result.scalar_one_or_none()

    rca_data: dict | None = None
    if rca is not None:
        rca_data = {
            "id": str(rca.id),
            "work_item_id": str(rca.work_item_id),
            "root_cause_category": rca.root_cause_category,
            "root_cause_detail": rca.root_cause_detail,
            "fix_applied": rca.fix_applied,
            "prevention_steps": rca.prevention_steps,
            "incident_start": rca.incident_start.isoformat() if rca.incident_start else None,
            "incident_end": rca.incident_end.isoformat() if rca.incident_end else None,
            "submitted_at": rca.submitted_at.isoformat() if rca.submitted_at else None,
            "submitted_by": rca.submitted_by,
        }

    return {
        "work_item": WorkItemResponse.model_validate(work_item).model_dump(mode="json"),
        "signals": signals,
        "rca": rca_data,
    }


# ---------------------------------------------------------------------------
# PUT /incidents/{incident_id}/status — state machine transition
# ---------------------------------------------------------------------------


@router.put(
    "/incidents/{incident_id}/status",
    response_model=WorkItemResponse,
    summary="Transition incident status",
)
async def update_incident_status(
    incident_id: uuid.UUID,
    body: WorkItemStatusUpdate,
    db: AsyncSession = Depends(get_db),
) -> WorkItemResponse:
    """
    Apply a state machine transition to the given work item.

    Valid transitions: OPEN → INVESTIGATING → RESOLVED → CLOSED
    RESOLVED → CLOSED requires a complete RCA to exist first.

    Returns HTTP 400 on invalid transition or missing RCA.
    """
    try:
        updated = await transition_work_item(incident_id, body.status, db)
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RCARequiredError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    # Invalidate incidents list cache so next GET reflects new status
    try:
        redis = get_redis()
        await redis.delete("dashboard:incidents:list")
    except Exception as exc:
        logger.warning("Failed to invalidate Redis cache after status update: %s", exc)

    return WorkItemResponse.model_validate(updated)


# ---------------------------------------------------------------------------
# POST /incidents/{incident_id}/rca — submit RCA and close incident
# ---------------------------------------------------------------------------


@router.post(
    "/incidents/{incident_id}/rca",
    summary="Submit RCA and close incident",
)
async def submit_rca(
    incident_id: uuid.UUID,
    body: RCACreate,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Save the Root Cause Analysis for a work item and attempt to close the incident.

    Flow:
      1. Validate work item exists and is in RESOLVED status.
      2. Persist RCA to PostgreSQL (with 3 retries).
      3. Transition work item to CLOSED via state machine (which also calculates MTTR).

    Returns HTTP 400 if the RCA is invalid or the incident is not RESOLVED.
    """
    # ── Verify work item exists ───────────────────────────────────────────────
    result = await db.execute(select(WorkItem).where(WorkItem.id == incident_id))
    work_item = result.scalar_one_or_none()
    if work_item is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found.")

    if work_item.status != "RESOLVED":
        raise HTTPException(
            status_code=400,
            detail=(
                f"RCA can only be submitted for RESOLVED incidents. "
                f"Current status: {work_item.status}"
            ),
        )

    # ── Persist RCA with retries ──────────────────────────────────────────────
    now = datetime.now(timezone.utc)

    for attempt in range(1, 4):
        try:
            rca_record = RCA(
                work_item_id=incident_id,
                root_cause_category=body.root_cause_category,
                root_cause_detail=body.root_cause_detail,
                fix_applied=body.fix_applied,
                prevention_steps=body.prevention_steps,
                incident_start=body.incident_start,
                incident_end=body.incident_end,
                submitted_at=now,
                submitted_by=body.submitted_by,
            )
            db.add(rca_record)
            await db.commit()
            logger.info("RCA persisted for WorkItem %s by %s", incident_id, body.submitted_by)
            break
        except Exception as exc:
            await db.rollback()
            logger.error(
                "RCA DB write attempt %d/3 failed for %s: %s", attempt, incident_id, exc
            )
            if attempt < 3:
                await asyncio.sleep(0.5)
            else:
                raise HTTPException(
                    status_code=500,
                    detail=f"Failed to save RCA after 3 attempts: {exc}",
                )

    # ── Transition to CLOSED via state machine ────────────────────────────────
    try:
        closed_item = await transition_work_item(incident_id, "CLOSED", db)
    except RCARequiredError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Invalidate list cache
    try:
        redis = get_redis()
        await redis.delete("dashboard:incidents:list")
    except Exception as exc:
        logger.warning("Failed to invalidate Redis cache after RCA submit: %s", exc)

    return {
        "message": "Incident closed successfully",
        "mttr_minutes": closed_item.mttr_minutes,
        "work_item": WorkItemResponse.model_validate(closed_item).model_dump(mode="json"),
    }
