"""
debouncer.py — Signal debouncing with per-component time windows.
Groups repeated signals from the same component into a single WorkItem
instead of creating thousands of duplicate incidents.
"""

import asyncio
import logging
import uuid
from datetime import datetime, timezone

from app.core.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# In-memory debounce state — protected by an asyncio.Lock
# ---------------------------------------------------------------------------

_debounce_lock: asyncio.Lock = asyncio.Lock()

# Structure:
# {
#   "CACHE_CLUSTER_01": {
#       "work_item_id": "uuid-string",
#       "count": 47,
#       "window_start": datetime (UTC, aware),
#   },
#   ...
# }
_debounce_state: dict[str, dict] = {}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def get_or_create_work_item(signal_data: dict) -> str:
    """
    Return an existing WorkItem ID if the debounce window is still active,
    or create a new WorkItem in PostgreSQL and start a fresh window.
    """
    from app.core.database import AsyncSessionLocal
    from app.models.work_item import WorkItem
    from sqlalchemy import update
    from app.core.redis_client import get_redis

    component_id: str = signal_data["component_id"]

    async with _debounce_lock:
        now = datetime.now(timezone.utc)
        entry = _debounce_state.get(component_id)

        # Check if an active window exists
        if entry is not None:
            elapsed = (now - entry["window_start"]).total_seconds()
            if elapsed < settings.debounce_window_seconds:
                # Active window — reuse existing work_item_id
                entry["count"] += 1
                count = entry["count"]
                work_item_id = entry["work_item_id"]

                # 1. Increment signal_count on the WorkItem in PostgreSQL
                try:
                    async with AsyncSessionLocal() as session:
                        await session.execute(
                            update(WorkItem)
                            .where(WorkItem.id == uuid.UUID(work_item_id))
                            .values(signal_count=WorkItem.signal_count + 1)
                        )
                        await session.commit()
                except Exception as exc:
                    logger.error("Failed to increment signal_count: %s", exc)

                # 3. Update Redis cache (Invalidate list)
                try:
                    redis = get_redis()
                    await redis.delete("dashboard:incidents:list")
                except Exception as exc:
                    logger.warning("Failed to invalidate Redis cache: %s", exc)

                if count >= settings.debounce_threshold:
                    logger.warning(
                        "⚠️  Debounce threshold hit for %s: %d signals", component_id, count
                    )

                logger.debug(
                    "Debounce HIT for %s — count=%d | WorkItem: %s",
                    component_id,
                    count,
                    work_item_id,
                )
                return work_item_id

        # No active window OR window expired — create new WorkItem
        work_item_id = await _create_work_item(signal_data, now)
        _debounce_state[component_id] = {
            "work_item_id": work_item_id,
            "count": 1,
            "window_start": now,
        }
        logger.info(
            "New debounce window opened for %s | WorkItem: %s",
            component_id,
            work_item_id,
        )
        
        # Invalidate Redis list cache because a NEW incident was created
        try:
            redis = get_redis()
            await redis.delete("dashboard:incidents:list")
        except Exception:
            pass

        return work_item_id


def get_debounce_state() -> dict[str, dict]:
    """
    Return a shallow copy of the current debounce state.
    Useful for health checks and debugging.
    """
    return dict(_debounce_state)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


async def _create_work_item(signal_data: dict, now: datetime) -> str:
    """
    Persist a new WorkItem to PostgreSQL with up to 3 retries.

    Args:
        signal_data: Raw signal dictionary.
        now:         Current UTC datetime used as start_time.

    Returns:
        String representation of the new WorkItem's UUID.
    """
    import asyncio

    from app.core.database import AsyncSessionLocal
    from app.models.work_item import WorkItem
    from app.services.alerting import get_alert_strategy

    component_id: str = signal_data["component_id"]
    component_type: str = signal_data.get("component_type", "NOSQL")
    severity: str = signal_data.get("severity", "P3")
    error_message: str = signal_data.get("error_message", "Unknown error")

    new_id = uuid.uuid4()
    title = f"{component_type} Failure — {component_id}"
    description = error_message[:200]

    for attempt in range(1, 4):
        try:
            async with AsyncSessionLocal() as session:
                work_item = WorkItem(
                    id=new_id,
                    component_id=component_id,
                    severity=severity,
                    status="OPEN",
                    title=title,
                    description=description,
                    signal_count=1,
                    start_time=now,
                    created_at=now,
                    updated_at=now,
                )
                session.add(work_item)
                await session.commit()
                await session.refresh(work_item)

            # Fire alert asynchronously (non-blocking)
            strategy = get_alert_strategy(component_type, severity)
            await strategy.send_alert(work_item)

            logger.info("WorkItem created: %s for %s", new_id, component_id)
            return str(new_id)

        except Exception as exc:
            logger.error(
                "DB write attempt %d/3 failed for WorkItem creation: %s",
                attempt,
                exc,
            )
            if attempt < 3:
                await asyncio.sleep(0.5)
            else:
                raise
    raise RuntimeError("Unreachable")  # Satisfy type checker
