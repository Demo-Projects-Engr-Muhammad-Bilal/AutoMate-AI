import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.chat import MessageOut


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=1, max_length=200)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=2000)


class SessionOut(BaseModel):
    access_token: str
    refresh_token: str
    expires_at: int | None = None
    email: str


class AdminMe(BaseModel):
    user_id: uuid.UUID
    email: str


class ConversationSummary(BaseModel):
    id: uuid.UUID
    channel: str
    customer_ref: str | None
    status: str
    handover_reason: str | None
    handover_requested_at: datetime | None
    message_count: int
    last_message: str | None
    created_at: datetime
    updated_at: datetime


class AdminMessageOut(MessageOut):
    metadata: dict = Field(default_factory=dict)


class ConversationDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    channel: str
    customer_ref: str | None
    status: str
    handover_reason: str | None
    handover_requested_at: datetime | None
    created_at: datetime
    updated_at: datetime
    messages: list[AdminMessageOut]


class ConversationStatusUpdate(BaseModel):
    status: str = Field(pattern=r"^(active|handover|closed)$")


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    filename: str
    size_bytes: int
    page_count: int | None
    chunk_count: int
    status: str
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class Overview(BaseModel):
    vehicles: dict[str, int]
    test_drives: dict[str, int]
    conversations: dict[str, int]
    documents: dict[str, int]
