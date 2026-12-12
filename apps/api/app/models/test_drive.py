"""Test-drive requests collected by the agent (any channel) and managed by admins."""

import uuid
from datetime import date, datetime, time, timezone

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, Time, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.vehicle import Vehicle

TEST_DRIVE_STATUSES = ("new", "contacted", "confirmed", "completed", "cancelled")


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TestDriveRequest(Base):
    __tablename__ = "test_drive_requests"
    __test__ = False  # not a pytest test class

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    vehicle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicles.id", ondelete="RESTRICT"), index=True)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="SET NULL"), index=True
    )
    channel: Mapped[str] = mapped_column(String(20), default="website")
    customer_name: Mapped[str] = mapped_column(String(120))
    contact_number: Mapped[str] = mapped_column(String(32))
    preferred_date: Mapped[date] = mapped_column(Date)
    preferred_time: Mapped[time] = mapped_column(Time)
    status: Mapped[str] = mapped_column(String(20), default="new")
    admin_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now, server_default=func.now()
    )

    vehicle: Mapped[Vehicle] = relationship(lazy="joined")

    @property
    def reference(self) -> str:
        """Short reference a customer can quote; the admin screen shows the same one."""
        return "TD-" + self.id.hex[:8].upper()
