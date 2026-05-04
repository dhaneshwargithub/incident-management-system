"""
main.py — FastAPI application entry point for the IMS Backend.
Configures middleware, lifespan startup/shutdown, and router registration.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.core.config import settings

# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Rate limiter (slowapi)
# ---------------------------------------------------------------------------

limiter = Limiter(key_func=get_remote_address, default_limits=[settings.rate_limit])


# ---------------------------------------------------------------------------
# Application lifespan — startup and shutdown hooks
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage startup and graceful shutdown of all external connections and background tasks."""

    print("IMS Backend Starting...", flush=True)

    # 1. PostgreSQL
    from app.core.database import init_db
    await init_db()
    print("PostgreSQL connected", flush=True)

    # 2. MongoDB
    from app.core.mongo import init_mongo, close_mongo
    await init_mongo()
    print("MongoDB connected", flush=True)

    # 3. Redis
    from app.core.redis_client import init_redis, close_redis
    await init_redis()
    print("Redis connected", flush=True)

    # 4. Background queue worker
    from app.services.ingestion_queue import queue_worker
    worker_task = asyncio.create_task(queue_worker(), name="queue_worker")
    print("Queue worker started", flush=True)

    # 5. Background metrics logger
    from app.services.metrics import throughput_logger
    metrics_task = asyncio.create_task(throughput_logger(), name="throughput_logger")
    print("Metrics logger started", flush=True)

    print(
        f"IMS Backend Ready! Docs at http://{settings.app_host}:{settings.app_port}/docs",
        flush=True,
    )

    yield  # ── Application runs here ──────────────────────────────────────────

    # Graceful shutdown
    logger.info("Shutting down IMS Backend…")
    worker_task.cancel()
    metrics_task.cancel()
    try:
        await asyncio.gather(worker_task, metrics_task, return_exceptions=True)
    except Exception:
        pass

    await close_mongo()
    await close_redis()
    logger.info("IMS Backend shut down cleanly.")


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------

app = FastAPI(
    title="IMS - Incident Management System",
    version="1.0.0",
    description=(
        "Mission-Critical Incident Management System — "
        "async signal ingestion, state-machine lifecycle, and automated MTTR tracking."
    ),
    lifespan=lifespan,
)

# Attach the slowapi limiter to the app state so middleware can access it
app.state.limiter = limiter

# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------

# CORS — open for development; restrict origins in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# slowapi rate limit middleware + 429 error handler
app.add_middleware(SlowAPIMiddleware)
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

from app.api.signals import router as signals_router      # noqa: E402
from app.api.incidents import router as incidents_router  # noqa: E402
from app.api.health import router as health_router        # noqa: E402
from app.api.aggregations import router as aggregations_router  # noqa: E402

app.include_router(signals_router)
app.include_router(incidents_router)
app.include_router(health_router)
app.include_router(aggregations_router)


# ---------------------------------------------------------------------------
# Root endpoint
# ---------------------------------------------------------------------------

@app.get("/", tags=["Root"], summary="Root ping")
async def root() -> dict:
    """Return a simple liveness message and link to the interactive API docs."""
    return {
        "message": "IMS Backend Running",
        "docs": "/docs",
        "version": "1.0.0",
    }


# ---------------------------------------------------------------------------
# Development entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=True,
        log_level="info",
    )
