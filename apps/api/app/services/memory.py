"""What the assistant remembers about one customer between chats.

A customer is a website browser (its random session id) or a WhatsApp number. The notes are short,
written and rewritten by the agent as the conversation develops, and given only to that customer's
own replies.
"""

import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, CustomerMemory
from app.services.handover import record_event

MAX_NOTES = 1000
_LONG_NUMBER = re.compile(r"\d(?:[ -]?\d){10,}")  # phone, ID card and bank card numbers


def get_notes(db: Session, channel: str, customer_ref: str | None) -> str:
    memory = db.get(CustomerMemory, (channel, customer_ref)) if customer_ref else None
    return memory.notes if memory else ""


def save_notes(db: Session, channel: str, customer_ref: str, notes: str) -> None:
    """Replace the notes. Long numbers are never kept."""
    text = _LONG_NUMBER.sub("[number removed]", notes.strip())[:MAX_NOTES]
    memory = db.get(CustomerMemory, (channel, customer_ref))
    if not text:
        if memory:
            db.delete(memory)
    elif memory:
        memory.notes, memory.updated_at = text, datetime.now(timezone.utc)
    else:
        db.add(CustomerMemory(channel=channel, customer_ref=customer_ref, notes=text))
    db.commit()


def forget_website_customer(db: Session, session_id: str) -> None:
    """"Delete chat": the customer and the assistant no longer see any of it. Staff keep the record."""
    now = datetime.now(timezone.utc)
    conversations = db.scalars(select(Conversation).where(
        Conversation.channel == "website", Conversation.customer_ref == session_id,
        Conversation.customer_deleted_at.is_(None))).all()
    for conversation in conversations:
        conversation.customer_deleted_at = now
        # Nobody is waiting for an answer any more.
        conversation.status, conversation.resolved_at = "closed", now
        conversation.assigned_to = conversation.assigned_email = conversation.assigned_at = None
        record_event(db, conversation, "deleted_by_customer")
    memory = db.get(CustomerMemory, ("website", session_id))
    if memory:
        db.delete(memory)
    db.commit()
