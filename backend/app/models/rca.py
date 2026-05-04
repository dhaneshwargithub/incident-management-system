"""
rca.py — SQLAlchemy async ORM model for the RCA (Root Cause Analysis) table.
Each RCA is a one-to-one record linked to a WorkItem.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class RCA(Base):
    """
    Database model for a Root Cause Analysis document.
    Required to transition a WorkItem from RESOLVED → CLOSED.
    """

    __tablename__ = "rcas"
    __table_args__ = (
        UniqueConstraint("work_item_id", name="uq_rca_work_item_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )

    work_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("work_items.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
        comment="Foreign key to the WorkItem this RCA belongs to",
    )

    root_cause_category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment=(
            "High-level failure category: "
            "DATABASE | NETWORK | APPLICATION | CACHE | QUEUE | "
            "INFRASTRUCTURE | UNKNOWN"
        ),
    )

    root_cause_detail: Mapped[str] = mapped_column(
        String(5000),
        nullable=False,
        comment="Detailed explanation of the root cause (min 20 chars)",
    )

    fix_applied: Mapped[str] = mapped_column(
        String(2000),
        nullable=False,
        comment="Description of the fix that was applied (min 10 chars)",
    )

    prevention_steps: Mapped[str] = mapped_column(
        String(2000),
        nullable=False,
        comment="Steps to prevent recurrence (min 10 chars)",
    )

    incident_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="UTC start time of the incident as reported in the RCA",
    )

    incident_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="UTC end time of the incident — must be after incident_start",
    )

    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="UTC timestamp when the RCA was submitted",
    )

    submitted_by: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Username of the engineer who submitted the RCA",
    )

    def __repr__(self) -> str:
        return (
            f"<RCA id={self.id} work_item_id={self.work_item_id} "
            f"category={self.root_cause_category}>"
        )
