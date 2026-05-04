"""
aggregations.py — Time-series signal aggregation endpoint.
Uses MongoDB's aggregation pipeline to group raw signals by time interval,
providing analytics data for monitoring dashboards and trend analysis.
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, Query
from app.core.mongo import get_signals_collection
from app.core.redis_client import cache_get, cache_set

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Aggregations"])


@router.get(
    "/signals/aggregations",
    summary="Time-series signal aggregations",
    responses={
        200: {"description": "Array of time-bucketed signal counts"},
        500: {"description": "Aggregation pipeline error"},
    },
)
async def get_signal_aggregations(
    interval: str = Query(
        default="hour",
        description="Time bucket granularity: 'minute' or 'hour'",
        pattern="^(minute|hour)$",
    ),
    hours: int = Query(
        default=24,
        ge=1,
        le=168,
        description="Lookback window in hours (max 168 = 7 days)",
    ),
    component_id: Optional[str] = Query(
        default=None,
        description="Optional: filter by a specific component_id",
    ),
) -> dict:
    """
    Aggregate raw signals from MongoDB into time-series buckets.

    Uses MongoDB's `$group` aggregation pipeline to compute signal counts
    per time interval. Results are cached in Redis for 30 seconds to avoid
    hammering MongoDB on every dashboard refresh.

    Returns:
        Dict with `interval`, `hours`, `total_signals`, and `buckets` array.
        Each bucket has `timestamp`, `count`, and optionally `component_id`.
    """
    cache_key = f"agg:{interval}:{hours}:{component_id or 'all'}"

    # ── Cache HIT ────────────────────────────────────────────────────────────
    cached = await cache_get(cache_key)
    if cached is not None:
        logger.debug("Aggregation cache HIT for %s", cache_key)
        return cached

    # ── Cache MISS — run MongoDB aggregation ─────────────────────────────────
    logger.debug("Aggregation cache MISS for %s — querying MongoDB", cache_key)

    collection = get_signals_collection()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)

    # Build the date format string for $dateToString
    date_format = "%Y-%m-%dT%H:00:00Z" if interval == "hour" else "%Y-%m-%dT%H:%M:00Z"

    # Build match stage
    match_stage: dict = {
        "timestamp": {"$gte": cutoff.isoformat()}
    }
    if component_id:
        match_stage["component_id"] = component_id

    # Build aggregation pipeline
    pipeline = [
        {"$match": match_stage},
        {
            "$addFields": {
                "parsed_ts": {
                    "$cond": {
                        "if": {"$eq": [{"$type": "$timestamp"}, "string"]},
                        "then": {"$dateFromString": {"dateString": "$timestamp"}},
                        "else": "$timestamp",
                    }
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "bucket": {
                        "$dateToString": {
                            "format": date_format,
                            "date": "$parsed_ts",
                        }
                    },
                    "component_id": "$component_id",
                },
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id.bucket": 1}},
        {"$limit": 500},
    ]

    try:
        results = []
        async for doc in collection.aggregate(pipeline):
            results.append({
                "timestamp": doc["_id"]["bucket"],
                "component_id": doc["_id"]["component_id"],
                "count": doc["count"],
            })

        response = {
            "interval": interval,
            "hours": hours,
            "component_id": component_id,
            "total_signals": sum(r["count"] for r in results),
            "buckets": results,
        }

        # Cache for 30 seconds
        await cache_set(cache_key, response, ttl=30)

        return response

    except Exception as exc:
        logger.error("Aggregation pipeline failed: %s", exc, exc_info=True)
        return {
            "interval": interval,
            "hours": hours,
            "component_id": component_id,
            "total_signals": 0,
            "buckets": [],
            "error": str(exc),
        }
