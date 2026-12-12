"""Last checks on model-written text: it must not invent a booking reference or a confirmation."""

import logging
import re
import uuid

from sqlalchemy.orm import Session

from app.models.conversation import Conversation
from app.services.bookings import when_text
from app.services.test_drives import OPEN_STATUSES, requests_for_customer

logger = logging.getLogger(__name__)
_REFERENCE = re.compile(r"\bTD-[0-9A-F]{8}\b", re.I)
# "your test drive is (already) booked / confirmed", but not "is not confirmed yet".
_CLAIM = re.compile(
    r"\b(test[ -]?drive|booking|appointment)\b[^.!?\n]{0,60}?\b(is|has been|was)\s+(now\s+|already\s+|successfully\s+)*"
    r"(booked|confirmed)\b|\b(i have|i've|we have|we've)\s+(now\s+|already\s+)?(booked|confirmed)\b", re.I)


def guard_booking_claims(db: Session, conversation_id: uuid.UUID, reply_text: str) -> str:
    """Return the reply, or a factual replacement when it claims something the database does not show."""
    reply_text = _without_unknown_references(db, conversation_id, reply_text)
    return _without_false_confirmation(db, conversation_id, reply_text)


def _without_unknown_references(db: Session, conversation_id: uuid.UUID, reply_text: str) -> str:
    """Never let an invented booking reference reach the customer."""
    quoted = {ref.upper() for ref in _REFERENCE.findall(reply_text)}
    if not quoted:
        return reply_text
    conversation = db.get(Conversation, conversation_id)
    known = {r.reference for r in requests_for_customer(db, conversation)}
    if quoted <= known:
        return reply_text
    logger.warning("Replaced an AI reply that quoted an unknown booking reference")
    return ("I couldn't find a test-drive request with that reference for you. "
            "I can check your requests, or ask the showroom team to look into it.")


def _without_false_confirmation(db: Session, conversation_id: uuid.UUID, reply_text: str) -> str:
    """A request is only "booked" or "confirmed" once staff have confirmed it."""
    if not _CLAIM.search(reply_text):
        return reply_text
    conversation = db.get(Conversation, conversation_id)
    requests = requests_for_customer(db, conversation)
    if any(r.status == "confirmed" for r in requests):
        return reply_text
    logger.warning("Replaced an AI reply that claimed a booking was confirmed")
    live = next((r for r in requests if r.status in OPEN_STATUSES), None)
    if live is None:
        return "Nothing is booked at the moment. Would you like me to prepare a test-drive request for you?"
    return (f"Your test-drive request {live.reference} for the {live.vehicle.display_name} on "
            f"{when_text(live.preferred_date, live.preferred_time)} has been received but is not confirmed yet: "
            "the showroom team will contact you to confirm it.")
