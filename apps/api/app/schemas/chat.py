import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.attachments import legacy_photo_attachments, safe_attachments, strip_image_urls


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
    # customer | ai | human (never exposes which admin wrote it)
    sender: Literal["customer", "ai", "human"] = "ai"

    @model_validator(mode="before")
    @classmethod
    def attachments_from_meta(cls, data):
        """Build attachments from a stored message's metadata (re-validated on every read).

        Older assistant messages that still contain photo links get those links turned into
        a gallery and removed from the text, so no message ever shows raw photo URLs."""
        if isinstance(data, dict):
            if "attachments" in data:
                return data
            fields, meta = dict(data), data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        else:
            meta = getattr(data, "meta", None) or {}
            fields = {"id": data.id, "role": data.role, "content": data.content, "created_at": data.created_at}
        attachments = safe_attachments(meta.get("attachments"))
        if fields.get("role") == "assistant":
            if not attachments:
                attachments = legacy_photo_attachments(fields["content"], meta)
            if attachments:
                fields["content"] = strip_image_urls(fields["content"]) or "Here are the photos."
        fields["attachments"] = attachments
        fields["sender"] = (("human" if meta.get("sender") == "human" else "ai")
                           if fields.get("role") == "assistant" else "customer")
        return fields


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    # None while a person is handling the conversation: the AI stays silent and the team answers here.
    reply: MessageOut | None = None
    status: str = "active"


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    channel: str
    status: str = "active"
    created_at: datetime
    messages: list[MessageOut]
