from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional

from sqlalchemy import CheckConstraint, DateTime, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class InferenceJob(Base):
    """One row per order received from the queue."""

    __tablename__ = "inference_jobs"

    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    product_id: Mapped[str] = mapped_column(String(64))
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    # "metadata" is a reserved attribute name in SQLAlchemy models.
    order_metadata: Mapped[Dict[str, Any]] = mapped_column("metadata", JSONB)
    status: Mapped[str] = mapped_column(String(16))
    attempts: Mapped[int] = mapped_column(Integer, server_default="1")
    error: Mapped[Optional[str]] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(
            "status IN ('processing', 'completed', 'failed')",
            name="ck_inference_jobs_status",
        ),
    )


class UserInsight(Base):
    """Dummy profile of a user, recalculated after each of their orders."""

    __tablename__ = "user_insights"

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    total_orders: Mapped[int] = mapped_column(Integer)
    total_quantity: Mapped[int] = mapped_column(Integer)
    total_spent: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    favorite_product_id: Mapped[str] = mapped_column(String(64))
    segment: Mapped[str] = mapped_column(String(16))
    summary: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
