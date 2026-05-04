"""
signals.py — POST /signals endpoint with rate limiting and backpressure.
Accepts incoming monitoring signals, validates them, and enqueues for async processing.
"""

import logging

from fastapi import APIRouter, Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.schemas.signal import SignalCreate
from app.services.ingestion_queue import enqueue_signal, signal_queue, signals_received

logger = logging.getLogger(__name__)

# Rate limiter — limit is read from settings in main.py; key = client IP
limiter = Limiter(key_func=get_remote_address)

router = APIRouter(tags=["Signals"])


@router.post(
    "/signals",
    status_code=202,
    summary="Ingest a monitoring signal",
    responses={
        202: {"description": "Signal accepted and queued for processing"},
        422: {"description": "Validation error — invalid signal payload"},
        429: {"description": "Rate limit exceeded"},
    },
)
@limiter.limit("1000/minute")
async def ingest_signal(request: Request, signal: SignalCreate) -> dict:
    """
    Accept a validated monitoring signal and place it on the async queue.

    This endpoint is intentionally NON-BLOCKING: it enqueues the signal and
    returns immediately. All DB/MongoDB/Redis writes happen in the background
    worker. This allows the endpoint to sustain very high throughput.

    Args:
        request: FastAPI Request (required by slowapi for IP-based rate limiting).
        signal:  Validated SignalCreate payload.

    Returns:
        Dict with status "queued" and current queue depth.
    """
    signal_dict = signal.model_dump(mode="json")

    # Non-blocking — drops signal if queue is full (backpressure)
    enqueue_signal(signal_dict)

    logger.debug(
        "Signal accepted from %s — component: %s | severity: %s",
        request.client.host if request.client else "unknown",
        signal.component_id,
        signal.severity,
    )

    return {
        "status": "queued",
        "queue_size": signal_queue.qsize(),
        "total_received": signals_received,
    }
