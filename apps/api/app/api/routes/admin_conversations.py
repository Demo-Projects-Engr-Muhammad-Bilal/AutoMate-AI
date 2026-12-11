"""Admin inbox: website and WhatsApp conversations in one place, with claim/assign/reply/resolve/resume."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.api.deps import Admin, DbSession
from app.integrations.whatsapp import WhatsAppSender, get_whatsapp_sender
from app.models.admin import AdminUser
from app.schemas.admin import (
    AdminMessageOut,
    AssignRequest,
    ClaimRequest,
    ConversationDetail,
    ConversationStatusUpdate,
    ConversationSummary,
    ReplyRequest,
    ResolveRequest,
    TeamMember,
)
from app.services import conversation_views as views
from app.services import handover, inbox

router = APIRouter(prefix="/api/admin", tags=["admin-inbox"])

Sender = Annotated[WhatsAppSender | None, Depends(get_whatsapp_sender)]


@router.get("/team", response_model=list[TeamMember])
def team(admin: Admin, db: DbSession) -> list[TeamMember]:
    """Admins a conversation can be assigned to."""
    rows = db.scalars(select(AdminUser).order_by(AdminUser.email)).all()
    return [TeamMember(user_id=r.user_id, email=r.email, role=r.role) for r in rows]


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    admin: Admin, db: DbSession,
    channel: Annotated[str | None, Query(pattern=r"^(website|whatsapp)$")] = None,
    status: Annotated[str | None, Query(pattern=r"^(active|handover|human|closed)$")] = None,
    assigned: Annotated[str | None, Query(pattern=r"^(me|unassigned)$")] = None,
    q: Annotated[str | None, Query(max_length=60)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ConversationSummary]:
    return views.list_summaries(db, channel=channel, status=status, assigned=assigned, admin_id=admin.user_id,
                                q=q, limit=limit, offset=offset)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: uuid.UUID, admin: Admin, db: DbSession) -> ConversationDetail:
    return views.get_detail(db, conversation_id)


@router.patch("/conversations/{conversation_id}", response_model=ConversationSummary)
def update_status(conversation_id: uuid.UUID, payload: ConversationStatusUpdate, admin: Admin, db: DbSession):
    """Sprint 2 compatible status change."""
    handover.set_conversation_status(db, conversation_id, payload.status, admin)
    return views.summary_for(db, conversation_id)


@router.post("/conversations/{conversation_id}/claim", response_model=ConversationSummary)
def claim(conversation_id: uuid.UUID, admin: Admin, db: DbSession, payload: ClaimRequest | None = None):
    handover.claim(db, conversation_id, admin, takeover=bool(payload and payload.takeover))
    return views.summary_for(db, conversation_id)


@router.post("/conversations/{conversation_id}/release", response_model=ConversationSummary)
def release(conversation_id: uuid.UUID, admin: Admin, db: DbSession):
    handover.release(db, conversation_id, admin)
    return views.summary_for(db, conversation_id)


@router.post("/conversations/{conversation_id}/assign", response_model=ConversationSummary)
def assign(conversation_id: uuid.UUID, payload: AssignRequest, admin: Admin, db: DbSession):
    handover.assign(db, conversation_id, admin, payload.admin_id)
    return views.summary_for(db, conversation_id)


@router.post("/conversations/{conversation_id}/resolve", response_model=ConversationSummary)
def resolve(conversation_id: uuid.UUID, admin: Admin, db: DbSession, payload: ResolveRequest | None = None):
    handover.resolve(db, conversation_id, admin, payload.note if payload else None)
    return views.summary_for(db, conversation_id)


@router.post("/conversations/{conversation_id}/resume-ai", response_model=ConversationSummary)
def resume_ai(conversation_id: uuid.UUID, admin: Admin, db: DbSession):
    handover.resume_ai(db, conversation_id, admin)
    return views.summary_for(db, conversation_id)


@router.post("/conversations/{conversation_id}/messages", response_model=AdminMessageOut, status_code=201)
def reply(conversation_id: uuid.UUID, payload: ReplyRequest, admin: Admin, db: DbSession, sender: Sender):
    message = inbox.send_reply(db, sender, conversation_id, admin, payload.message, payload.client_message_id)
    return _message_out(db, conversation_id, message.id)


@router.post("/conversations/{conversation_id}/messages/{message_id}/retry", response_model=AdminMessageOut)
def retry(conversation_id: uuid.UUID, message_id: uuid.UUID, admin: Admin, db: DbSession, sender: Sender):
    inbox.retry_delivery(db, sender, conversation_id, message_id, admin)
    return _message_out(db, conversation_id, message_id)


def _message_out(db, conversation_id: uuid.UUID, message_id: uuid.UUID) -> AdminMessageOut:
    detail = views.get_detail(db, conversation_id)
    return next(m for m in detail.messages if m.id == message_id)
