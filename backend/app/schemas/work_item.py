"""
work_item.py — Pydantic v2 schemas for WorkItem API responses and mutations.
Separates full detail, lightweight list, and status-update shapes.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class WorkItemResponse(BaseModel):
    """Full work item representation returned by GET /incidents/{id}."""

    id: uuid.UUID
    component_id: str
    severity: str
    status: str
    title: str
    description: str
    assigned_to: Optional[str] = None
    signal_count: int
    start_time: datetime
    end_time: Optional[datetime] = None
    mttr_minutes: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WorkItemStatusUpdate(BaseModel):
    """
    Request body for PUT /incidents/{id}/status.
    Only contains the new status value; state machine validates the transition.
    """

    status: str = Field(
        ...,
        description="Target status for the work item",
        examples=["INVESTIGATING"],
    )


class WorkItemListResponse(BaseModel):
    """
    Lightweight work item shape used in list views.
    Includes title, description, mttr_minutes and created_at for dashboard display.
    """

    id: uuid.UUID
    component_id: str
    severity: str
    status: str
    title: str
    description: str
    signal_count: int
    start_time: datetime
    created_at: datetime
    mttr_minutes: Optional[float] = None

    model_config = {"from_attributes": True}
