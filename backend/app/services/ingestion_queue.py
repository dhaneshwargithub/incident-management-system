"""
ingestion_queue.py — Async signal queue with backpressure and background worker.
Uses asyncio.Queue as an in-memory buffer to decouple HTTP ingestion from
the slower DB / MongoDB / Redis pipeline.
"""

import asyncio
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global queue — 50 000 item capacity provides ~50 seconds of buffer
# at 1000 signals/second before backpressure kicks in.
# ---------------------------------------------------------------------------

signal_queue: asyncio.Queue = asyncio.Queue(maxsize=50_000)

# Counters (module-level, shared with metrics.py)
signals_received: int = 0           # Total signals accepted into queue (all time)
signals_received_window: int = 0    # Signals accepted in the current 5-second window


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def enqueue_signal(signal_data: dict) -> None:
    """
    Attempt to place a signal dictionary onto the queue without blocking.

    Backpressure: If the queue is full, the signal is DROPPED with a warning.
    This prevents memory exhaustion and preserves application stability.

    Args:
        signal_data: Dict representation of a validated SignalCreate payload.
    """
    global signals_received, signals_received_window

    try:
        signal_queue.put_nowait(signal_data)
        signals_received += 1
        signals_received_window += 1
        logger.debug("Signal enqueued. Queue size: %d", signal_queue.qsize())
    except asyncio.QueueFull:
        logger.warning(
            "⚠️  Signal queue FULL (%d items) — signal from component '%s' DROPPED",
            signal_queue.qsize(),
            signal_data.get("component_id", "UNKNOWN"),
        )


async def queue_worker() -> None:
    """
    Background worker that continuously drains the signal queue.

    Reads one item at a time, delegates to process_signal(), and calls
    task_done() regardless of success or failure. Exceptions are logged
    and swallowed so the loop NEVER stops.
    """
    logger.info("Queue worker started — waiting for signals…")
    while True:
        signal_data: dict | None = None
        try:
            signal_data = await signal_queue.get()
            await process_signal(signal_data)
        except Exception as exc:
            logger.error(
                "Queue worker: unhandled exception processing signal from '%s': %s",
                (signal_data or {}).get("component_id", "UNKNOWN"),
                exc,
                exc_info=True,
            )
        finally:
            signal_queue.task_done()


async def process_signal(signal_data: dict) -> None:
    """
    Full processing pipeline for a single dequeued signal:
      1. Debounce → get or create a WorkItem in PostgreSQL.
      2. Persist raw signal to MongoDB.
      3. Update Redis dashboard cache.

    Args:
        signal_data: Dict representation of the raw signal.
    """
    # Deferred imports to avoid circular dependencies at module load time
    from app.services.debouncer import get_or_create_work_item
    from app.core.mongo import get_signals_collection
    from app.core.redis_client import get_redis

    component_id: str = signal_data.get("component_id", "UNKNOWN")
    severity: str = signal_data.get("severity", "P3")

    # ── Step 1: Debounce ─────────────────────────────────────────────────────
    work_item_id = await get_or_create_work_item(signal_data)
    signal_data["work_item_id"] = work_item_id

    # ── Step 2: Persist to MongoDB ───────────────────────────────────────────
    for attempt in range(1, 4):
        try:
            collection = get_signals_collection()
            doc = {
                **signal_data,
                "ingested_at": datetime.now(timezone.utc).isoformat(),
            }
            # Convert datetime objects to ISO strings for MongoDB
            if "timestamp" in doc and hasattr(doc["timestamp"], "isoformat"):
                doc["timestamp"] = doc["timestamp"].isoformat()
            await collection.insert_one(doc)
            break
        except Exception as exc:
            logger.error(
                "MongoDB write attempt %d/3 failed for signal from %s: %s",
                attempt,
                component_id,
                exc,
            )
            if attempt < 3:
                await asyncio.sleep(0.5)
            else:
                logger.error("Giving up MongoDB write for signal from %s", component_id)

    # ── Step 3: Update Redis dashboard cache ─────────────────────────────────
    for attempt in range(1, 4):
        try:
            redis = get_redis()
            await redis.hset(
                "dashboard:active",
                work_item_id,
                f'{{"status":"OPEN","severity":"{severity}","component":"{component_id}"}}',
            )
            break
        except Exception as exc:
            logger.error(
                "Redis update attempt %d/3 failed for WorkItem %s: %s",
                attempt,
                work_item_id,
                exc,
            )
            if attempt < 3:
                await asyncio.sleep(0.5)
            else:
                logger.error("Giving up Redis update for WorkItem %s", work_item_id)
