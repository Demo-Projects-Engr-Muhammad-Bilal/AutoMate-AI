import uuid
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TestDriveStatus = Literal["new", "contacted", "confirmed", "completed", "cancelled"]


class TestDriveVehicle(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    __test__ = False

    id: uuid.UUID
    display_name: str
    availability: str
    is_active: bool


class TestDriveOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    __test__ = False

    id: uuid.UUID
    vehicle_id: uuid.UUID
    vehicle: TestDriveVehicle
    conversation_id: uuid.UUID | None
    channel: str
    customer_name: str
    contact_number: str
    preferred_date: date
    preferred_time: time
    status: str
    admin_notes: str | None
    created_at: datetime
    updated_at: datetime
    reference: str


class TestDriveUpdate(BaseModel):
    __test__ = False

    status: TestDriveStatus | None = None
    admin_notes: str | None = Field(default=None, max_length=2000)
