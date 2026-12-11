"""Showroom vehicle inventory. The single source of truth for prices and availability."""

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import JSON, Boolean, DateTime, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base

TRANSMISSIONS = ("automatic", "manual", "cvt", "dct", "other")
FUEL_TYPES = ("petrol", "diesel", "hybrid", "plug_in_hybrid", "electric", "cng", "lpg", "other")
CONDITIONS = ("new", "used", "certified_pre_owned")
AVAILABILITY = ("available", "reserved", "sold")

JsonType = JSON().with_variant(JSONB(), "postgresql")


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    make: Mapped[str] = mapped_column(String(60))
    model: Mapped[str] = mapped_column(String(60))
    variant: Mapped[str | None] = mapped_column(String(80))
    model_year: Mapped[int] = mapped_column(Integer)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="PKR")
    transmission: Mapped[str] = mapped_column(String(20))
    fuel_type: Mapped[str] = mapped_column(String(20))
    body_type: Mapped[str | None] = mapped_column(String(30))
    mileage_km: Mapped[int] = mapped_column(Integer, default=0)
    condition: Mapped[str] = mapped_column(String(20))
    color: Mapped[str | None] = mapped_column(String(40))
    description: Mapped[str | None] = mapped_column(Text)
    specifications: Mapped[dict] = mapped_column(JsonType, default=dict)
    availability: Mapped[str] = mapped_column(String(20), default="available")
    images: Mapped[list] = mapped_column(JsonType, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now, server_default=func.now()
    )

    @property
    def display_name(self) -> str:
        parts = [str(self.model_year), self.make, self.model, self.variant or ""]
        return " ".join(p for p in parts if p).strip()
