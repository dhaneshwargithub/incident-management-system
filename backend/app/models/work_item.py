"""
work_item.py — SQLAlchemy async ORM model for the WorkItem table.
Represents an active or historical incident tracked by the IMS.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class WorkItem(Base):
    """
    Database model for an incident work item.
    Tracks the full lifecycle of a detected incident from OPEN to CLOSED.
    """

    __tablename__ = "work_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )

    component_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
        comment="Component that generated the incident, e.g. CACHE_CLUSTER_01",
    )

    severity: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="Incident priority: P0, P1, P2, or P3",
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="OPEN",
        comment="Lifecycle status: OPEN | INVESTIGATING | RESOLVED | CLOSED",
    )

    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        String(2000),
        nullable=False,
    )

    assigned_to: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Username or team responsible for resolving this incident",
    )

    signal_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Total number of signals grouped into this work item",
    )

    start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="UTC timestamp of the first signal that opened this incident",
    )

    end_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="UTC timestamp when the incident was closed (RCA submitted)",
    )

    mttr_minutes: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Mean Time To Repair in minutes, auto-calculated on close",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return (
            f"<WorkItem id={self.id} component={self.component_id} "
            f"severity={self.severity} status={self.status}>"
        )
