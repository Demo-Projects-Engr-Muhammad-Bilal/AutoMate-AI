"""WhatsApp channel: webhook parsing, duplicate protection and replies.

Customer messages go through the same `handle_customer_message` (and so the same
LangGraph agent, tools, RAG and handover) as the website. This module only adapts
the WhatsApp transport: who the customer is, how text is formatted and how photos
and delivery statuses are handled.
"""

import hashlib
import hmac
import logging
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.integrations.whatsapp import WhatsAppSendError, WhatsAppSender
from app.models.conversation import Conversation, Message
from app.models.whatsapp import WhatsAppMessage
from app.services import rate_limit
from app.services.attachments import safe_attachments
from app.services.conversation import handle_customer_message
from app.services.llm import LLMClient

logger = logging.getLogger(__name__)

CHANNEL = "whatsapp"
MAX_INBOUND_CHARS = 2000
MAX_PHOTOS = 5
UNSUPPORTED_REPLY = "Sorry, I can only read text messages at the moment. Please type your question."
FAILURE_REPLY = ("Sorry, I'm having trouble answering right now. Please try again in a few minutes, "
                 "or reply \"human\" and our showroom team will contact you.")
BUSY_REPLY = ("You're sending messages very quickly. Please wait a few minutes and write again, "
              "and we'll be happy to help.")
_STATUS_ORDER = {"accepted": 0, "sent": 1, "delivered": 2, "read": 3}


# ---------- webhook security ------------------------------------------------------------------

def valid_signature(raw_body: bytes, header: str | None, app_secret: str) -> bool:
    """Meta signs the exact request body with the app secret (HMAC-SHA256)."""
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256=").strip().lower())


# ---------- parsing ---------------------------------------------------------------------------

@dataclass
class Inbound:
    wa_message_id: str
    wa_id: str
    kind: str
    text: str | None = None
    name: str | None = None


@dataclass
class StatusUpdate:
    wa_message_id: str
    status: str
    error: str | None = None


@dataclass
class WebhookBatch:
    messages: list[Inbound] = field(default_factory=list)
    statuses: list[StatusUpdate] = field(default_factory=list)


_WA_ID = re.compile(r"^\d{6,20}$")


def parse_webhook(payload: dict) -> WebhookBatch:
    batch = WebhookBatch()
    if not isinstance(payload, dict) or payload.get("object") != "whatsapp_business_account":
        return batch
    for entry in payload.get("entry") or []:
        for change in (entry or {}).get("changes") or []:
            if (change or {}).get("field") != "messages":
                continue
            value = change.get("value") or {}
            names = {c.get("wa_id"): (c.get("profile") or {}).get("name") for c in value.get("contacts") or []
                     if isinstance(c, dict)}
            for m in value.get("messages") or []:
                if not isinstance(m, dict):
                    continue
                wa_id, wamid, kind = str(m.get("from", "")), str(m.get("id", "")), str(m.get("type", "unknown"))
                if not _WA_ID.match(wa_id) or not wamid:
                    logger.warning("Skipped a WhatsApp message without a usable sender phone number (type=%s)", kind)
                    continue
                text = None
                if kind == "text":
                    text = str((m.get("text") or {}).get("body") or "")
                elif kind == "button":
                    text, kind = str((m.get("button") or {}).get("text") or ""), "text"
                elif kind == "interactive":
                    inter = m.get("interactive") or {}
                    reply = inter.get("button_reply") or inter.get("list_reply") or {}
                    text, kind = str(reply.get("title") or ""), "text"
                batch.messages.append(Inbound(wamid[:255], wa_id, kind[:20], (text or "").strip() or None,
                                              names.get(wa_id)))
            for st in value.get("statuses") or []:
                if not isinstance(st, dict) or not st.get("id"):
                    continue
                errors = st.get("errors") or []
                err = None
                if errors and isinstance(errors[0], dict):
                    err = f"{errors[0].get('title') or 'error'} (code {errors[0].get('code')})"
                batch.statuses.append(StatusUpdate(str(st["id"])[:255], str(st.get("status", "")), err))
    return batch


# ---------- duplicate protection and status tracking -------------------------------------------

def claim_inbound(db: Session, msg: Inbound) -> bool:
    """Record an inbound message once. False means Meta re-delivered a message we already have."""
    if db.get(WhatsAppMessage, msg.wa_message_id) is not None:
        return False
    db.add(WhatsAppMessage(wa_message_id=msg.wa_message_id, direction="inbound", wa_id=msg.wa_id,
                           kind=msg.kind, status="received"))
    try:
        db.commit()
    except IntegrityError:  # a concurrent delivery of the same message won the race
        db.rollback()
        return False
    return True


def apply_status(db: Session, update: StatusUpdate) -> bool:
    row = db.get(WhatsAppMessage, update.wa_message_id)
    if row is None or row.direction != "outbound":
        return False
    if update.status == "failed":
        row.status, row.error = "failed", (update.error or "failed")[:500]
    elif update.status in _STATUS_ORDER and _STATUS_ORDER[update.status] > _STATUS_ORDER.get(row.status, -1):
        row.status = update.status  # statuses can arrive out of order; never move backwards
    else:
        return False
    db.commit()
    return True


# ---------- formatting --------------------------------------------------------------------------

def to_whatsapp_text(markdown: str) -> str:
    """Convert the agent's Markdown to WhatsApp formatting (*bold*, _italic_, • lists)."""
    text = markdown.replace("\r\n", "\n")
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", lambda m: m[2] if m[1] == m[2] else f"{m[1]} ({m[2]})", text)
    text = re.sub(r"^[ \t]{0,3}#{1,6}[ \t]*(.+?)[ \t]*#*[ \t]*$", "\x00\\1\x00", text, flags=re.M)
    text = re.sub(r"(\*\*|__)(.+?)\1", "\x00\\2\x00", text)
    text = re.sub(r"^([ \t]*)[*+-][ \t]+", "\\1• ", text, flags=re.M)
    text = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])", "_\\1_", text)
    text = text.replace("\x00", "*")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def split_text(text: str, limit: int = 4000) -> list[str]:
    parts, current = [], ""
    for para in text.split("\n\n"):
        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) <= limit:
            current = candidate
            continue
        if current:
            parts.append(current)
        while len(para) > limit:
            parts.append(para[:limit])
            para = para[limit:]
        current = para
    if current:
        parts.append(current)
    return parts or [""]


# ---------- processing --------------------------------------------------------------------------

def current_conversation(db: Session, wa_id: str) -> Conversation | None:
    """A WhatsApp customer keeps one ongoing conversation until an admin closes it."""
    return db.scalars(
        select(Conversation)
        .where(Conversation.channel == CHANNEL, Conversation.customer_ref == wa_id, Conversation.status != "closed")
        .order_by(Conversation.updated_at.desc())
        .limit(1)
    ).first()


def _set_inbound(db: Session, wamid: str, status: str, conversation_id: uuid.UUID | None = None,
                 error: str | None = None) -> None:
    row = db.get(WhatsAppMessage, wamid)
    if row is not None:
        row.status = status
        row.conversation_id = conversation_id or row.conversation_id
        row.error = error[:500] if error else row.error
        db.commit()


def _send(db: Session, sender: WhatsAppSender | None, wa_id: str, conversation_id: uuid.UUID | None,
          message_id: uuid.UUID | None, kind: str, call) -> bool:
    """Send one WhatsApp message and log it (sent id, or the failure)."""
    if sender is None:
        logger.error("WhatsApp reply not sent: WHATSAPP_ACCESS_TOKEN / WHATSAPP_PHONE_NUMBER_ID not configured")
        db.add(WhatsAppMessage(wa_message_id=f"unsent-{uuid.uuid4()}", direction="outbound", wa_id=wa_id,
                               conversation_id=conversation_id, message_id=message_id, kind=kind,
                               status="failed", error="Sending is not configured"))
        db.commit()
        return False
    try:
        wamid = call(sender)
    except WhatsAppSendError as exc:
        db.add(WhatsAppMessage(wa_message_id=f"failed-{uuid.uuid4()}", direction="outbound", wa_id=wa_id,
                               conversation_id=conversation_id, message_id=message_id, kind=kind,
                               status="failed", error=str(exc)[:500]))
        db.commit()
        return False
    db.add(WhatsAppMessage(wa_message_id=wamid, direction="outbound", wa_id=wa_id, conversation_id=conversation_id,
                           message_id=message_id, kind=kind, status="accepted"))
    db.commit()
    return True


def deliver_reply(db: Session, sender: WhatsAppSender | None, wa_id: str, reply: Message) -> bool:
    ok = True
    for part in split_text(to_whatsapp_text(reply.content)):
        ok &= _send(db, sender, wa_id, reply.conversation_id, reply.id, "text", lambda s, p=part: s.send_text(wa_id, p))
    for gallery in safe_attachments((reply.meta or {}).get("attachments")):
        for image in gallery["images"][:MAX_PHOTOS]:
            ok &= _send(db, sender, wa_id, reply.conversation_id, reply.id, "image",
                        lambda s, im=image: s.send_image(wa_id, im["url"], im["alt"]))
    return ok


def deliver_text(db: Session, sender: WhatsAppSender | None, wa_id: str, message: Message) -> bool:
    """Send a human-written message as-is (no Markdown conversion: the admin typed WhatsApp text)."""
    ok = True
    for part in split_text(message.content.strip()):
        ok &= _send(db, sender, wa_id, message.conversation_id, message.id, "text", lambda s, p=part: s.send_text(wa_id, p))
    return ok


def _fail(db: Session, sender: WhatsAppSender | None, msg: Inbound, conversation_id: uuid.UUID | None,
          error: str) -> None:
    """Apologise to the customer and record why their message was not answered."""
    _send(db, sender, msg.wa_id, conversation_id, None, "text", lambda s: s.send_text(msg.wa_id, FAILURE_REPLY))
    _set_inbound(db, msg.wa_message_id, "error", conversation_id, error=error)


def recover_interrupted(
    session_factory: sessionmaker, sender: WhatsAppSender | None, now: datetime | None = None
) -> int:
    """Messages a restart left unanswered: apologise and ask the customer to send them again.

    Meta already got a 200 for them, so it will not redeliver. Only recent ones are touched (older than
    a few minutes, so a message still being answered is left alone; younger than a day, inside
    WhatsApp's reply window).
    """
    now = now or datetime.now(timezone.utc)
    handled = 0
    with session_factory() as db:
        rows = db.scalars(select(WhatsAppMessage).where(
            WhatsAppMessage.direction == "inbound",
            WhatsAppMessage.status.in_(("received", "processing")),
            WhatsAppMessage.created_at < now - timedelta(minutes=3),
            WhatsAppMessage.created_at > now - timedelta(hours=23),
        )).all()
        for row in rows:
            claimed = db.execute(update(WhatsAppMessage)
                                 .where(WhatsAppMessage.wa_message_id == row.wa_message_id,
                                        WhatsAppMessage.status == row.status)
                                 .values(status="error", error="Interrupted by a restart")).rowcount
            db.commit()
            if not claimed:  # another instance took it
                continue
            conversation = current_conversation(db, row.wa_id)
            if conversation is None or conversation.status == "active":
                _send(db, sender, row.wa_id, conversation.id if conversation else None, None, "text",
                      lambda s, to=row.wa_id: s.send_text(to, FAILURE_REPLY))
            handled += 1
    if handled:
        logger.warning("Recovered %d WhatsApp message(s) interrupted by a restart", handled)
    return handled


def process_inbound(session_factory: sessionmaker, llm: LLMClient, sender: WhatsAppSender | None,
                    msg: Inbound, allowed: set[str] | None = None) -> None:
    """Background task: run the shared agent for one inbound WhatsApp message and reply."""
    with session_factory() as db:
        if allowed and msg.wa_id not in allowed:
            _set_inbound(db, msg.wa_message_id, "ignored", error="Number not in WHATSAPP_ALLOWED_NUMBERS")
            return
        conv = current_conversation(db, msg.wa_id)
        conv_id = conv.id if conv else None
        if msg.kind != "text" or not msg.text:
            if msg.kind in {"reaction", "unsupported", "system", "ephemeral"}:
                _set_inbound(db, msg.wa_message_id, "ignored", conv_id)
                return
            if conv is None or conv.status == "active":  # never send automated text while a person handles it
                _send(db, sender, msg.wa_id, conv_id, None, "text", lambda s: s.send_text(msg.wa_id, UNSUPPORTED_REPLY))
            _set_inbound(db, msg.wa_message_id, "ignored", conv_id, error=f"Unsupported type: {msg.kind}")
            return
        if conv is None or conv.status == "active":  # messages for a person are always kept
            try:
                rate_limit.check_whatsapp(msg.wa_id)
            except rate_limit.Exceeded as exc:
                if exc.first:  # one notice per window, so a flood does not get a flood back
                    _send(db, sender, msg.wa_id, conv_id, None, "text",
                          lambda s: s.send_text(msg.wa_id, BUSY_REPLY))
                _set_inbound(db, msg.wa_message_id, "ignored", conv_id, error="Rate limited")
                return
        _set_inbound(db, msg.wa_message_id, "processing", conv_id)
        try:
            conversation, reply = handle_customer_message(
                db, llm, channel=CHANNEL, text=msg.text[:MAX_INBOUND_CHARS], conversation_id=conv_id,
                customer_ref=msg.wa_id,
            )
        except AppError as exc:
            db.rollback()
            conv_id = getattr(exc, "conversation_id", None) or conv_id
            logger.warning("WhatsApp message %s not answered: %s", msg.wa_message_id[-12:], exc.code)
            _fail(db, sender, msg, conv_id, exc.code)
            return
        except Exception:
            db.rollback()
            logger.exception("WhatsApp message processing failed")
            _fail(db, sender, msg, conv_id, "internal_error")
            return
        if reply is None:  # a person is handling this conversation: the message is stored for them
            _set_inbound(db, msg.wa_message_id, "processed", conversation.id)
            return
        delivered = deliver_reply(db, sender, msg.wa_id, reply)
        _set_inbound(db, msg.wa_message_id, "processed" if delivered else "error", conversation.id,
                     error=None if delivered else "Reply could not be delivered")
