"""Admin replies: send a human-written message to the customer on the conversation's own channel."""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.integrations.whatsapp import WhatsAppSender
from app.models.conversation import Conversation, Message
from app.models.whatsapp import WhatsAppMessage
from app.services import handover
from app.services.whatsapp import deliver_text

logger = logging.getLogger(__name__)

MAX_REPLY_CHARS = 2000


def human_messages(conversation: Conversation) -> list[Message]:
    return [m for m in conversation.messages if m.role == "assistant" and (m.meta or {}).get("sender") == "human"]


def _deliver(db: Session, sender: WhatsAppSender | None, conversation: Conversation, message: Message) -> None:
    """Website: stored means delivered (the customer's chat picks it up). WhatsApp: send through the Cloud API."""
    meta = dict(message.meta or {})
    if conversation.channel == "whatsapp" and conversation.customer_ref:
        ok = deliver_text(db, sender, conversation.customer_ref, message)
        meta["delivery"] = "sent" if ok else "failed"
        if not ok:
            failed = db.scalars(
                select(WhatsAppMessage).where(WhatsAppMessage.message_id == message.id, WhatsAppMessage.status == "failed")
                .order_by(WhatsAppMessage.created_at.desc())
            ).first()
            meta["delivery_error"] = (failed.error if failed else "Could not be sent")[:300]
        else:
            meta.pop("delivery_error", None)
    else:
        meta["delivery"] = "delivered"
    message.meta = meta
    db.commit()
    db.refresh(message)


def send_reply(db: Session, sender: WhatsAppSender | None, conversation_id: uuid.UUID, actor, text: str,
               client_message_id: str) -> Message:
    text = (text or "").strip()
    if not text:
        raise BadRequestError("Write a message first.")
    if len(text) > MAX_REPLY_CHARS:
        raise BadRequestError(f"Messages can be at most {MAX_REPLY_CHARS} characters.")
    conversation = db.get(Conversation, conversation_id, with_for_update=True)
    if conversation is None:
        raise NotFoundError("Conversation not found.")

    # Idempotency: the same client_message_id never creates (or sends) a second message.
    for existing in human_messages(conversation):
        if (existing.meta or {}).get("client_message_id") == client_message_id:
            return existing

    if conversation.status == "closed":
        raise BadRequestError("This conversation is resolved. Resume the AI or wait for the customer to write again.")
    if conversation.customer_deleted_at is not None:
        raise BadRequestError("The customer deleted this chat, so they would not see a reply.")
    if conversation.status != "human" or conversation.assigned_to != actor.user_id:
        if conversation.status in ("handover", "active") or conversation.assigned_to is None:
            conversation = handover.claim(db, conversation_id, actor)  # replying implies taking it
        else:
            raise ConflictError(f"Being handled by {conversation.assigned_email or 'another admin'}. Take it over first.")

    message = Message(
        conversation_id=conversation.id, role="assistant", content=text,
        meta={"sender": "human", "admin_id": str(actor.user_id), "admin_email": actor.email,
              "client_message_id": client_message_id},
    )
    db.add(message)
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(message)
    _deliver(db, sender, conversation, message)
    return message


def retry_delivery(db: Session, sender: WhatsAppSender | None, conversation_id: uuid.UUID, message_id: uuid.UUID,
                   actor) -> Message:
    conversation = db.get(Conversation, conversation_id)
    message = db.get(Message, message_id)
    if conversation is None or message is None or message.conversation_id != conversation.id:
        raise NotFoundError("Message not found.")
    meta = message.meta or {}
    if meta.get("sender") != "human" or meta.get("delivery") != "failed":
        raise BadRequestError("Only a failed admin message can be sent again.")
    if conversation.status == "human" and conversation.assigned_to not in (None, actor.user_id):
        raise ConflictError(f"Being handled by {conversation.assigned_email or 'another admin'}.")
    message.meta = {**meta, "retry_count": int(meta.get("retry_count", 0)) + 1,
                    "last_retry_at": datetime.now(timezone.utc).isoformat()}
    db.commit()
    _deliver(db, sender, conversation, message)
    return message
