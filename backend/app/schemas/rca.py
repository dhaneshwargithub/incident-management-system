"""
rca.py — Pydantic v2 schema for Root Cause Analysis submission.
Enforces minimum content lengths and chronological ordering of dates.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class RCACreate(BaseModel):
    """
    Request body for POST /incidents/{id}/rca.
    All fields must be filled in; incident_end must be after incident_start.
    """

    root_cause_category: Literal[
        "DATABASE",
        "NETWORK",
        "APPLICATION",
        "CACHE",
        "QUEUE",
        "INFRASTRUCTURE",
        "UNKNOWN",
    ] = Field(
        ...,
        description="High-level category describing what failed",
    )

    root_cause_detail: str = Field(
        ...,
        min_length=20,
        max_length=5000,
        description="Detailed description of the root cause (minimum 20 characters)",
    )

    fix_applied: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Description of the remediation applied (minimum 10 characters)",
    )

    prevention_steps: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Steps taken to prevent recurrence (minimum 10 characters)",
    )

    incident_start: datetime = Field(
        ...,
        description="UTC start time of the incident",
    )

    incident_end: datetime = Field(
        ...,
        description="UTC end time of the incident — must be after incident_start",
    )

    submitted_by: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Username of the engineer submitting the RCA",
    )

    @model_validator(mode="after")
    def validate_incident_timeline(self) -> "RCACreate":
        """Ensure incident_end is strictly after incident_start."""
        if self.incident_end <= self.incident_start:
            raise ValueError("incident_end must be after incident_start")
        return self

    model_config = {
        "json_schema_extra": {
            "example": {
                "root_cause_category": "CACHE",
                "root_cause_detail": "Redis connection pool was exhausted due to connection leak in v2.3.1",
                "fix_applied": "Restarted Redis cluster and deployed v2.3.2 with leak fix",
                "prevention_steps": "Added connection pool monitoring and circuit breaker",
                "incident_start": "2024-01-15T10:00:00Z",
                "incident_end": "2024-01-15T11:30:00Z",
                "submitted_by": "jane.doe",
            }
        }
    }
