"""Channel-agnostic conversation handling.

Both the website chat endpoint and (in Sprint 3) the WhatsApp webhook call
`handle_customer_message`, so they share persistence and the same agent.
"""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.graph import run_agent
from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.models.conversation import Conversation, Message
from app.services.llm import ChatTurn, LLMClient

logger = logging.getLogger(__name__)


def get_or_create_conversation(
    db: Session, channel: str, conversation_id: uuid.UUID | None, customer_ref: str | None
) -> Conversation:
    if conversation_id is not None:
        conversation = db.get(Conversation, conversation_id)
        # A conversation is only reachable by the same channel and customer that started it.
        if conversation is None or conversation.channel != channel or conversation.customer_ref != customer_ref:
            raise NotFoundError("Conversation not found.")
        return conversation
    conversation = Conversation(channel=channel, customer_ref=customer_ref)
    db.add(conversation)
    db.flush()
    return conversation


def load_history(db: Session, conversation_id: uuid.UUID, limit: int) -> list[ChatTurn]:
    rows = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
    ).all()
    return [ChatTurn(role=m.role, content=m.content) for m in reversed(rows)]  # type: ignore[arg-type]


def handle_customer_message(
    db: Session,
    llm: LLMClient,
    *,
    channel: str,
    text: str,
    conversation_id: uuid.UUID | None = None,
    customer_ref: str | None = None,
) -> tuple[Conversation, Message]:
    """Persist the customer message, run the shared agent and persist the reply.

    The customer's message is committed before the AI call so it is never lost.
    If the AI call fails, the error propagates and no assistant message is stored.
    """
    settings = get_settings()
    conversation = get_or_create_conversation(db, channel, conversation_id, customer_ref)
    db.add(Message(conversation_id=conversation.id, role="user", content=text, meta={}))
    db.commit()

    history = load_history(db, conversation.id, settings.max_history_messages)
    try:
        reply_text = run_agent(llm, channel, history, settings.max_history_messages)
    except AppError as exc:
        # Let the caller keep using this conversation when it retries.
        exc.conversation_id = conversation.id
        raise

    reply = Message(conversation_id=conversation.id, role="assistant", content=reply_text, meta={"provider": llm.name})
    db.add(reply)
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(reply)
    return conversation, reply


def get_customer_conversation(db: Session, conversation_id: uuid.UUID, channel: str, customer_ref: str) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.channel != channel or conversation.customer_ref != customer_ref:
        raise NotFoundError("Conversation not found.")
    return conversation
