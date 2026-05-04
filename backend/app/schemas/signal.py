"""
signal.py — Pydantic v2 schema for incoming monitoring signals.
Validates and normalises raw signal data before it enters the processing queue.
"""

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


class SignalCreate(BaseModel):
    """
    Schema for a raw signal submitted to POST /signals.
    Represents a single error or anomaly event from a monitored component.
    """

    component_id: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Unique identifier of the component that emitted the signal, e.g. 'CACHE_CLUSTER_01'",
        examples=["CACHE_CLUSTER_01"],
    )

    component_type: Literal["CACHE", "RDBMS", "API", "QUEUE", "NOSQL", "MCP"] = Field(
        ...,
        description="Category of the component emitting the signal",
    )

    error_message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Human-readable description of the error or anomaly",
    )

    severity: Literal["P0", "P1", "P2", "P3"] = Field(
        ...,
        description="Incident priority as assessed by the emitting component",
    )

    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional arbitrary key-value metadata attached to the signal",
    )

    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of the signal; defaults to current UTC time",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "component_id": "CACHE_CLUSTER_01",
                "component_type": "CACHE",
                "error_message": "Connection pool exhausted — all 512 slots are in use",
                "severity": "P1",
                "metadata": {"host": "redis-01.internal", "port": 6379},
            }
        }
    }
