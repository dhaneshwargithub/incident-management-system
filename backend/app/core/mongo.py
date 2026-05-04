"""
mongo.py — Async MongoDB client using Motor.
Exposes collection accessor and creates necessary indexes on startup.
"""

import logging
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorCollection

from app.core.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level client — initialised once on startup via init_mongo()
# ---------------------------------------------------------------------------

_mongo_client: AsyncIOMotorClient | None = None


def get_mongo_client() -> AsyncIOMotorClient:
    """Return the module-level Motor client. Must call init_mongo() first."""
    if _mongo_client is None:
        raise RuntimeError("MongoDB client is not initialised. Call init_mongo() first.")
    return _mongo_client


def get_signals_collection() -> AsyncIOMotorCollection:
    """
    Return the 'raw_signals' collection from the configured MongoDB database.
    Used by services to store and query raw signal documents.
    """
    client = get_mongo_client()
    db = client[settings.mongo_db]
    return db["raw_signals"]


async def init_mongo() -> None:
    """
    Initialise the Motor async client and create performance indexes.
    Must be called during application startup.
    """
    global _mongo_client

    _mongo_client = AsyncIOMotorClient(settings.mongo_url)

    # Verify connectivity with a lightweight ping
    await _mongo_client.admin.command("ping")

    # Create indexes on commonly queried fields
    collection = get_signals_collection()
    await collection.create_index("component_id", background=True)
    await collection.create_index("work_item_id", background=True)
    await collection.create_index("timestamp", background=True)

    logger.info("MongoDB client initialised and indexes created.")


async def close_mongo() -> None:
    """Close the Motor client gracefully on application shutdown."""
    global _mongo_client
    if _mongo_client is not None:
        _mongo_client.close()
        _mongo_client = None
        logger.info("MongoDB client closed.")
