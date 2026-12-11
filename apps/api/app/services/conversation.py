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
from app.core.errors import AIServiceUnavailableError, AppError, NotFoundError
from app.models.conversation import Conversation, Message
from app.services.attachments import strip_image_urls
from app.services.handover import record_event
from app.services.llm import ChatTurn, LLMClient
from app.tools import ToolContext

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


def _model_view(message: Message) -> ChatTurn:
    """Stored text, plus the vehicle ids an earlier reply talked about, so follow-ups such as
    "book the second one" can use the right vehicle_id without another search."""
    content = message.content
    if message.role == "assistant":
        # Never show the model photo links from older replies; photos are attachments now.
        content = strip_image_urls(content) or content
    refs = (message.meta or {}).get("vehicle_refs") if message.role == "assistant" else None
    if refs:
        listed = "; ".join(f"{name} = {vid}" for vid, name in list(refs.items())[:10])
        content += f"\n\n[reference: vehicle ids mentioned above: {listed}]"
    return ChatTurn(role=message.role, content=content)  # type: ignore[arg-type]


def load_history(db: Session, conversation_id: uuid.UUID, limit: int) -> list[ChatTurn]:
    rows = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
    ).all()
    return [_model_view(m) for m in reversed(rows)]


def handle_customer_message(
    db: Session,
    llm: LLMClient,
    *,
    channel: str,
    text: str,
    conversation_id: uuid.UUID | None = None,
    customer_ref: str | None = None,
) -> tuple[Conversation, Message | None]:
    """Persist the customer message, run the shared agent and persist the reply.

    The AI answers only while the conversation is `active`. When it is waiting for a person or an
    admin is handling it, the customer's message is stored and no AI reply is made (reply is None).
    A customer writing in a resolved conversation reopens it for the AI.

    The customer's message is committed before the AI call so it is never lost.
    If the AI call fails, the error propagates and no assistant message is stored.
    """
    settings = get_settings()
    conversation = get_or_create_conversation(db, channel, conversation_id, customer_ref)
    if conversation.status == "closed":
        conversation.status, conversation.assigned_to, conversation.assigned_email = "active", None, None
        conversation.assigned_at = conversation.resolved_at = None
        record_event(db, conversation, "reopened_by_customer")
    db.add(Message(conversation_id=conversation.id, role="user", content=text, meta={}))
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    if conversation.status != "active":
        logger.info("Conversation %s is handled by a person (status=%s); no AI reply", conversation.id, conversation.status)
        return conversation, None

    history = load_history(db, conversation.id, settings.max_history_messages)
    ctx = ToolContext(db=db, channel=channel, conversation_id=conversation.id)
    try:
        reply_text = run_agent(
            llm, channel, history, settings.max_history_messages, ctx=ctx, max_rounds=settings.max_tool_rounds
        )
        # The model must never echo the internal reference notes added in _model_view.
        reply_text = "\n".join(line for line in reply_text.splitlines() if not line.strip().startswith("[reference:")).strip()
        # Photos are delivered as structured attachments, never as raw links in the text.
        reply_text = strip_image_urls(reply_text)
        if not reply_text and ctx.attachments:
            reply_text = "Here are the photos."
        if not reply_text:
            raise AIServiceUnavailableError()
    except AppError as exc:
        # Let the caller keep using this conversation when it retries.
        exc.conversation_id = conversation.id
        raise

    db.refresh(conversation)  # tools may have changed it (handover), or an admin may have claimed it meanwhile
    if conversation.status == "human":
        # An admin took over while the AI was thinking: the AI must not speak over them.
        logger.info("Discarded an AI reply for conversation %s: an admin claimed it meanwhile", conversation.id)
        return conversation, None
    meta: dict = {"provider": llm.name}
    if ctx.actions:
        meta["tools"] = ctx.actions
    if ctx.vehicle_refs:
        meta["vehicle_refs"] = ctx.vehicle_refs
    if ctx.attachments:
        meta["attachments"] = ctx.attachments
    reply = Message(conversation_id=conversation.id, role="assistant", content=reply_text, meta=meta)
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
