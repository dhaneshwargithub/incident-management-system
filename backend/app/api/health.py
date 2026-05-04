"""
health.py — GET /health endpoint.
Checks connectivity to PostgreSQL, MongoDB, and Redis, and reports queue depth.
"""

import logging
import time
from datetime import datetime, timezone

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.services.ingestion_queue import signal_queue

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Health"])

# Track server start time for uptime calculation
_start_time: float = time.time()


@router.get("/health", summary="System health check")
async def health_check() -> JSONResponse:
    """
    Check liveness of all external dependencies.

    Returns HTTP 200 if all services are reachable, HTTP 503 if any are down.
    Response body includes per-service status strings and queue depth.
    """
    results: dict[str, str] = {}
    all_healthy = True

    # ── PostgreSQL ────────────────────────────────────────────────────────────
    try:
        from sqlalchemy import text
        from app.core.database import engine

        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        results["postgres"] = "connected"
    except Exception as exc:
        results["postgres"] = f"error: {exc}"
        all_healthy = False
        logger.error("Health check — PostgreSQL error: %s", exc)

    # ── MongoDB ───────────────────────────────────────────────────────────────
    try:
        from app.core.mongo import get_mongo_client

        client = get_mongo_client()
        await client.admin.command("ping")
        results["mongodb"] = "connected"
    except Exception as exc:
        results["mongodb"] = f"error: {exc}"
        all_healthy = False
        logger.error("Health check — MongoDB error: %s", exc)

    # ── Redis ─────────────────────────────────────────────────────────────────
    try:
        from app.core.redis_client import get_redis

        redis = get_redis()
        await redis.ping()
        results["redis"] = "connected"
    except Exception as exc:
        results["redis"] = f"error: {exc}"
        all_healthy = False
        logger.error("Health check — Redis error: %s", exc)

    # ── Build response ────────────────────────────────────────────────────────
    uptime_seconds = int(time.time() - _start_time)
    body = {
        "status": "healthy" if all_healthy else "degraded",
        "postgres": results.get("postgres", "unknown"),
        "mongodb": results.get("mongodb", "unknown"),
        "redis": results.get("redis", "unknown"),
        "queue_size": signal_queue.qsize(),
        "uptime_seconds": uptime_seconds,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }

    status_code = 200 if all_healthy else 503
    return JSONResponse(content=body, status_code=status_code)
