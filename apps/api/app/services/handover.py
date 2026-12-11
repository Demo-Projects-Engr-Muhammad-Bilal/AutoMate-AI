"""Human handover: the conversation lifecycle between the AI and the showroom team.

    active --(AI tool / customer asks / admin flags)--> handover   (AI paused, waiting for a person)
    handover --claim--> human                                      (AI paused, one admin owns it)
    human --release--> handover      human --assign--> human (another admin)
    human/handover --resolve--> closed
    any --resume AI--> active                                      (explicit; AI answers again)

The AI answers only while the status is "active" (see services.conversation).
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, ConflictError, NotFoundError, PermissionDeniedError
from app.models.admin import AdminUser
from app.models.conversation import Conversation, ConversationEvent
from app.services.roles import at_least

PAUSED_STATUSES = ("handover", "human")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _get(db: Session, conversation_id: uuid.UUID) -> Conversation:
    conversation = db.get(Conversation, conversation_id, with_for_update=True)
    if conversation is None:
        raise NotFoundError("Conversation not found.")
    return conversation


def record_event(db: Session, conversation: Conversation, type_: str, actor_email: str | None = None,
                 detail: str | None = None) -> None:
    db.add(ConversationEvent(conversation_id=conversation.id, type=type_, actor_email=actor_email,
                             detail=(detail or None) and detail[:500]))


def _finish(db: Session, conversation: Conversation) -> Conversation:
    conversation.updated_at = _now()
    db.commit()
    db.refresh(conversation)
    return conversation


def request_handover(db: Session, conversation_id: uuid.UUID, reason: str) -> Conversation:
    """Called by the AI tool (or an admin flag): move to the human queue. A conversation that an
    admin already claimed stays claimed."""
    conversation = _get(db, conversation_id)
    reason = " ".join((reason or "").split())[:500] or "Customer asked for a human."
    if conversation.status not in PAUSED_STATUSES:
        conversation.status = "handover"
        conversation.handover_requested_at = _now()
        conversation.handover_reason = reason
        conversation.resolved_at = None
        record_event(db, conversation, "handover_requested", None, reason)
    db.commit()
    db.refresh(conversation)
    return conversation


def _can_manage(actor, conversation: Conversation) -> bool:
    """The holder, or an admin/owner, may change a claimed conversation; anyone may act on an unclaimed one."""
    return conversation.assigned_to in (None, actor.user_id) or at_least(actor.role, "admin")


def claim(db: Session, conversation_id: uuid.UUID, actor, takeover: bool = False) -> Conversation:
    conversation = _get(db, conversation_id)
    if conversation.status == "closed":
        raise BadRequestError("This conversation is resolved. Resume the AI or wait for the customer to write again.")
    holder = conversation.assigned_to
    if conversation.status == "human" and holder not in (None, actor.user_id):
        if not (takeover and at_least(actor.role, "admin")):
            raise ConflictError(f"Already being handled by {conversation.assigned_email or 'another admin'}.")
    if conversation.status == "human" and holder == actor.user_id:
        return conversation
    previous = conversation.assigned_email if conversation.status == "human" else None
    conversation.status = "human"
    conversation.assigned_to, conversation.assigned_email, conversation.assigned_at = actor.user_id, actor.email, _now()
    conversation.handover_requested_at = conversation.handover_requested_at or _now()
    conversation.resolved_at = None
    record_event(db, conversation, "taken_over" if previous else "claimed", actor.email,
                 f"from {previous}" if previous else None)
    return _finish(db, conversation)


def release(db: Session, conversation_id: uuid.UUID, actor) -> Conversation:
    conversation = _get(db, conversation_id)
    if conversation.status != "human":
        raise BadRequestError("This conversation is not claimed.")
    if not _can_manage(actor, conversation):
        raise PermissionDeniedError("Only the admin handling this conversation can release it.")
    conversation.status = "handover"
    conversation.assigned_to = conversation.assigned_email = conversation.assigned_at = None
    record_event(db, conversation, "released", actor.email)
    return _finish(db, conversation)


def assign(db: Session, conversation_id: uuid.UUID, actor, target_user_id: uuid.UUID) -> Conversation:
    conversation = _get(db, conversation_id)
    if conversation.status == "closed":
        raise BadRequestError("This conversation is resolved.")
    if not _can_manage(actor, conversation):
        raise PermissionDeniedError("Only the admin handling this conversation, or an admin, can assign it.")
    target = db.get(AdminUser, target_user_id)
    if target is None:
        raise NotFoundError("That admin account was not found.")
    conversation.status = "human"
    conversation.assigned_to, conversation.assigned_email, conversation.assigned_at = target.user_id, target.email, _now()
    conversation.handover_requested_at = conversation.handover_requested_at or _now()
    record_event(db, conversation, "assigned", actor.email, f"to {target.email}")
    return _finish(db, conversation)


def resolve(db: Session, conversation_id: uuid.UUID, actor, note: str | None = None) -> Conversation:
    conversation = _get(db, conversation_id)
    if conversation.status == "closed":
        return conversation
    if not _can_manage(actor, conversation):
        raise PermissionDeniedError("Only the admin handling this conversation can resolve it.")
    conversation.status = "closed"
    conversation.resolved_at = _now()
    record_event(db, conversation, "resolved", actor.email, note)
    return _finish(db, conversation)


def resume_ai(db: Session, conversation_id: uuid.UUID, actor) -> Conversation:
    conversation = _get(db, conversation_id)
    if conversation.status == "active":
        return conversation
    if not _can_manage(actor, conversation):
        raise PermissionDeniedError("Only the admin handling this conversation can hand it back to the AI.")
    conversation.status = "active"
    conversation.assigned_to = conversation.assigned_email = conversation.assigned_at = None
    conversation.resolved_at = None
    record_event(db, conversation, "ai_resumed", actor.email)
    return _finish(db, conversation)


def set_conversation_status(db: Session, conversation_id: uuid.UUID, status: str, actor) -> Conversation:
    """Backwards-compatible status change (Sprint 2 API), routed through the lifecycle above."""
    if status == "active":
        return resume_ai(db, conversation_id, actor)
    if status == "closed":
        return resolve(db, conversation_id, actor)
    if status == "handover":
        conversation = _get(db, conversation_id)
        if conversation.status == "human":
            return release(db, conversation_id, actor)
        return request_handover(db, conversation_id, conversation.handover_reason or "Flagged by an admin.")
    raise BadRequestError("Unknown conversation status.")
