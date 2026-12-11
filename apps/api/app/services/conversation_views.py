"""Read models for the admin inbox: summaries, details and delivery information."""

import uuid

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models.conversation import Conversation, ConversationEvent, Message
from app.models.whatsapp import WhatsAppMessage
from app.schemas.admin import ConversationDetail, ConversationEventOut, ConversationSummary
from app.services.attachments import markdown_to_plain
from app.services.handover import PAUSED_STATUSES

_DELIVERY_RANK = {"failed": 4, "accepted": 0, "sent": 1, "delivered": 2, "read": 3}
_STATUS_ORDER = case({"handover": 0, "human": 1, "active": 2}, value=Conversation.status, else_=3)


def _summary(conv: Conversation, n: int, last: str | None, last_role: str | None) -> ConversationSummary:
    return ConversationSummary(
        id=conv.id, channel=conv.channel, customer_ref=conv.customer_ref, status=conv.status,
        handover_reason=conv.handover_reason, handover_requested_at=conv.handover_requested_at,
        assigned_to=conv.assigned_to, assigned_email=conv.assigned_email, assigned_at=conv.assigned_at,
        message_count=n, last_message=markdown_to_plain(last or "")[:160] or None, last_message_role=last_role,
        awaiting_reply=conv.status in PAUSED_STATUSES and last_role == "user",
        created_at=conv.created_at, updated_at=conv.updated_at,
    )


def list_summaries(db: Session, *, channel: str | None, status: str | None, assigned: str | None,
                   admin_id: uuid.UUID, q: str | None, limit: int, offset: int) -> list[ConversationSummary]:
    last_content = (select(Message.content).where(Message.conversation_id == Conversation.id)
                    .order_by(Message.created_at.desc()).limit(1).correlate(Conversation).scalar_subquery())
    last_role = (select(Message.role).where(Message.conversation_id == Conversation.id)
                 .order_by(Message.created_at.desc()).limit(1).correlate(Conversation).scalar_subquery())
    count = (select(func.count()).select_from(Message).where(Message.conversation_id == Conversation.id)
             .correlate(Conversation).scalar_subquery())
    stmt = select(Conversation, count, last_content, last_role)
    if channel:
        stmt = stmt.where(Conversation.channel == channel)
    if status:
        stmt = stmt.where(Conversation.status == status)
    if assigned == "me":
        stmt = stmt.where(Conversation.assigned_to == admin_id)
    elif assigned == "unassigned":
        stmt = stmt.where(Conversation.assigned_to.is_(None))
    if q:
        like = f"%{q.strip().lstrip('+')}%"
        stmt = stmt.where(Conversation.customer_ref.ilike(like) | Conversation.assigned_email.ilike(like))
    stmt = stmt.order_by(_STATUS_ORDER, Conversation.updated_at.desc()).limit(limit).offset(offset)
    return [_summary(conv, n or 0, last, role) for conv, n, last, role in db.execute(stmt).all()]


def summary_for(db: Session, conversation_id: uuid.UUID) -> ConversationSummary:
    return get_detail(db, conversation_id, include_messages=False)


def _delivery(db: Session, conv: Conversation) -> tuple[dict, dict]:
    status: dict[uuid.UUID, str] = {}
    error: dict[uuid.UUID, str] = {}
    if conv.channel != "whatsapp":
        return status, error
    since = {m.id: (m.meta or {}).get("last_retry_at") for m in conv.messages if (m.meta or {}).get("retry_count")}
    rows = db.scalars(select(WhatsAppMessage).where(WhatsAppMessage.conversation_id == conv.id,
                                                    WhatsAppMessage.message_id.isnot(None))
                      .order_by(WhatsAppMessage.created_at))
    for row in rows:
        if row.message_id in since and since[row.message_id] and row.created_at.isoformat() < since[row.message_id]:
            continue  # an earlier attempt that was retried: only the latest attempt counts
        prev = status.get(row.message_id)
        # A reply can be several WhatsApp messages (text parts, photos): show the least advanced
        # status, or "failed" if any part failed.
        if prev is None or row.status == "failed" or (prev != "failed" and _DELIVERY_RANK.get(row.status, 0) < _DELIVERY_RANK.get(prev, 0)):
            status[row.message_id] = row.status
            if row.status == "failed" and row.error:
                error[row.message_id] = row.error
    return status, error


def get_detail(db: Session, conversation_id: uuid.UUID, include_messages: bool = True) -> ConversationDetail:
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        raise NotFoundError("Conversation not found.")
    messages = conv.messages
    last = messages[-1] if messages else None
    base = _summary(conv, len(messages), last.content if last else None, last.role if last else None)
    delivery, errors = _delivery(db, conv) if include_messages else ({}, {})
    events = db.scalars(select(ConversationEvent).where(ConversationEvent.conversation_id == conv.id)
                        .order_by(ConversationEvent.created_at)).all() if include_messages else []
    out = []
    for m in messages if include_messages else []:
        meta = {k: v for k, v in (m.meta or {}).items() if k != "client_message_id"}
        if m.id in delivery:
            meta["whatsapp_delivery"] = delivery[m.id]
        if m.id in errors:
            meta["whatsapp_error"] = errors[m.id]
        out.append({"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at, "metadata": meta})
    return ConversationDetail(**base.model_dump(), resolved_at=conv.resolved_at, messages=out,
                              events=[ConversationEventOut(id=e.id, type=e.type, actor_email=e.actor_email,
                                                           detail=e.detail, created_at=e.created_at) for e in events])
