"""
redis_client.py — Async Redis client using aioredis.
Provides helper functions for JSON-serialised cache operations.
"""

import json
import logging
from typing import Any

import redis.asyncio as aioredis
from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level client — initialised once on startup via init_redis()
# ---------------------------------------------------------------------------

_redis_client: Redis | None = None


def get_redis() -> Redis:
    """Return the module-level Redis client. Must call init_redis() first."""
    if _redis_client is None:
        raise RuntimeError("Redis client is not initialised. Call init_redis() first.")
    return _redis_client


async def init_redis() -> None:
    """
    Initialise the async Redis connection pool.
    Must be called during application startup.
    """
    global _redis_client

    _redis_client = await aioredis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        max_connections=20,
    )

    # Verify connectivity
    await _redis_client.ping()
    logger.info("Redis client initialised and connected.")


async def close_redis() -> None:
    """Close the Redis connection gracefully on application shutdown."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.close()
        _redis_client = None
        logger.info("Redis client closed.")


# ---------------------------------------------------------------------------
# Cache helper functions
# ---------------------------------------------------------------------------

async def cache_set(key: str, value: Any, ttl: int = 60) -> None:
    """
    Serialise *value* to JSON and store it in Redis under *key* with a TTL.

    Args:
        key:   Redis key string.
        value: Any JSON-serialisable Python value.
        ttl:   Time-to-live in seconds (default 60).
    """
    client = get_redis()
    serialised = json.dumps(value, default=str)
    await client.set(key, serialised, ex=ttl)


async def cache_get(key: str) -> Any | None:
    """
    Retrieve and deserialise the JSON value stored at *key* in Redis.

    Returns:
        Deserialised Python value, or None if the key does not exist.
    """
    client = get_redis()
    raw = await client.get(key)
    if raw is None:
        return None
    return json.loads(raw)
