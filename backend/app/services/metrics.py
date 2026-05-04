"""
metrics.py — Background throughput logger.
Prints signals/sec, queue depth, and cumulative totals every 5 seconds.
"""

import asyncio
import logging

logger = logging.getLogger(__name__)


async def throughput_logger() -> None:
    """
    Infinite background task that logs signal throughput every 5 seconds.

    Reads and resets the rolling 5-second counter from ingestion_queue
    to compute an accurate signals/sec rate. Exceptions are caught so
    the loop never dies silently.
    """
    # Deferred import to avoid circular import at module load time
    import app.services.ingestion_queue as iq

    logger.info("Throughput logger started — reporting every 5 seconds.")
    while True:
        try:
            await asyncio.sleep(5)

            # Snapshot and reset the rolling window counter atomically
            window_count: int = iq.signals_received_window
            iq.signals_received_window = 0

            rate: float = window_count / 5.0
            queue_size: int = iq.signal_queue.qsize()
            total: int = iq.signals_received

            message = (
                f"[METRICS] Signals/sec: {rate:.1f} | "
                f"Queue size: {queue_size} | "
                f"Total received: {total}"
            )
            logger.info(message)
            print(message, flush=True)

        except Exception as exc:
            logger.error("Throughput logger encountered an error: %s", exc, exc_info=True)
