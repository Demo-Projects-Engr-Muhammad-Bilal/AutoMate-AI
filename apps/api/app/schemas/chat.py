import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.attachments import safe_attachments


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: uuid.UUID | None = None
    # Anonymous random browser identifier. Only this session can continue or read its conversations.
    session_id: str = Field(min_length=16, max_length=120, pattern=r"^[A-Za-z0-9_-]+$")

    @field_validator("message")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be empty")
        return value


class ImageOut(BaseModel):
    url: str
    alt: str


class AttachmentOut(BaseModel):
    """Structured content shown with a message, e.g. a vehicle's photo gallery."""

    type: Literal["vehicle_gallery"]
    title: str
    images: list[ImageOut]


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    attachments: list[AttachmentOut] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def attachments_from_meta(cls, data):
        """Build attachments from a stored message's metadata (re-validated on every read)."""
        if isinstance(data, dict):
            if "attachments" not in data and isinstance(data.get("metadata"), dict):
                data = {**data, "attachments": safe_attachments(data["metadata"].get("attachments"))}
            return data
        meta = getattr(data, "meta", None) or {}
        return {"id": data.id, "role": data.role, "content": data.content, "created_at": data.created_at,
                "attachments": safe_attachments(meta.get("attachments"))}


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    reply: MessageOut


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    channel: str
    created_at: datetime
    messages: list[MessageOut]
