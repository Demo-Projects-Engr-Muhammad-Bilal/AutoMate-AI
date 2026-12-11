"""Human handover: flag a conversation for the showroom team, and let admins resolve it."""

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models.conversation import Conversation


def request_handover(db: Session, conversation_id: uuid.UUID, reason: str) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise NotFoundError("Conversation not found.")
    reason = " ".join((reason or "").split())[:500] or "Customer asked for a human."
    if conversation.status != "handover":
        conversation.handover_requested_at = datetime.now(timezone.utc)
    conversation.status = "handover"
    conversation.handover_reason = reason
    db.commit()
    db.refresh(conversation)
    return conversation


def set_conversation_status(db: Session, conversation_id: uuid.UUID, status: str) -> Conversation:
    if status not in ("active", "handover", "closed"):
        raise BadRequestError("Unknown conversation status.")
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise NotFoundError("Conversation not found.")
    conversation.status = status
    if status == "handover" and conversation.handover_requested_at is None:
        conversation.handover_requested_at = datetime.now(timezone.utc)
        conversation.handover_reason = conversation.handover_reason or "Flagged by an admin."
    db.commit()
    db.refresh(conversation)
    return conversation
