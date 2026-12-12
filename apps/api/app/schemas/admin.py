import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.chat import MessageOut


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=1, max_length=200)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=2000)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ResetPasswordRequest(BaseModel):
    access_token: str = Field(min_length=20, max_length=4000)
    password: str = Field(min_length=10, max_length=200)


class SessionOut(BaseModel):
    access_token: str
    refresh_token: str
    expires_at: int | None = None
    email: str
    role: str = "agent"


class AdminMe(BaseModel):
    user_id: uuid.UUID
    email: str
    role: str = "agent"


class ConversationSummary(BaseModel):
    id: uuid.UUID
    channel: str
    customer_ref: str | None
    status: str  # active | handover | human | closed
    handover_reason: str | None
    handover_requested_at: datetime | None
    assigned_to: uuid.UUID | None = None
    assigned_email: str | None = None
    assigned_at: datetime | None = None
    message_count: int
    last_message: str | None
    last_message_role: str | None = None
    awaiting_reply: bool = False  # paused for a person and the customer wrote last
    created_at: datetime
    updated_at: datetime


class AdminMessageOut(MessageOut):
    metadata: dict = Field(default_factory=dict)


class ConversationEventOut(BaseModel):
    id: uuid.UUID
    type: str
    actor_email: str | None
    detail: str | None
    created_at: datetime


class ConversationDetail(ConversationSummary):
    resolved_at: datetime | None = None
    messages: list[AdminMessageOut]
    events: list[ConversationEventOut] = Field(default_factory=list)


class ConversationStatusUpdate(BaseModel):
    status: str = Field(pattern=r"^(active|handover|closed)$")


class ClaimRequest(BaseModel):
    takeover: bool = False


class AssignRequest(BaseModel):
    admin_id: uuid.UUID


class ResolveRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class ReplyRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    # Chosen by the browser per send; a retry of the same send is never delivered twice.
    client_message_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class TeamMember(BaseModel):
    user_id: uuid.UUID
    email: str
    role: str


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


class DailyConversations(BaseModel):
    date: str  # ISO date, UTC
    website: int = 0
    whatsapp: int = 0


class Overview(BaseModel):
    daily: list[DailyConversations] = []
    vehicles: dict[str, int]
    test_drives: dict[str, int]
    conversations: dict[str, int]
    documents: dict[str, int]
