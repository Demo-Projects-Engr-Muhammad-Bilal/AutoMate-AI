"""Conversational test-drive booking: summary first, then the customer's confirmation.

The model cannot save, change or cancel a request on its own. It first *prepares* the
action, which validates the details and produces a summary stored with the reply. Only
in a later customer turn can it *confirm*, and confirming takes no arguments, so what is
saved is exactly what the customer was shown.

The pending summary and the outcome live in the assistant message metadata
(`booking_draft`, `booking_result`), so no extra table is needed.
"""

import re
import uuid
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models.conversation import Conversation, Message
from app.models.test_drive import TestDriveRequest
from app.services import test_drives as td
from app.services.confirmation import is_clear_yes

# How long a shown summary can still be confirmed.
DRAFT_TTL = timedelta(hours=24)

FIELD_LABELS = {
    "customer_name": "the customer's name",
    "contact_number": "a contact number",
    "preferred_date": "a preferred date",
    "preferred_time": "a preferred time",
}


def pending_state(db: Session, conversation_id: uuid.UUID) -> tuple[str, dict] | None:
    """What the assistant's LAST reply was about: a summary awaiting a yes ("draft") or a
    saved outcome ("result"). Anything said in between makes an older summary void."""
    last = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id, Message.role == "assistant")
        .order_by(Message.created_at.desc())
        .limit(1)
    ).first()
    meta = (last.meta or {}) if last else {}
    if meta.get("booking_result"):
        return "result", meta["booking_result"]
    if meta.get("booking_draft"):
        return "draft", meta["booking_draft"]
    return None


def latest_customer_text(db: Session, conversation_id: uuid.UUID) -> str:
    return db.scalars(
        select(Message.content)
        .where(Message.conversation_id == conversation_id, Message.role == "user")
        .order_by(Message.created_at.desc())
        .limit(1)
    ).first() or ""


class NotAClearYes(BadRequestError):
    """The customer's reply was not an unambiguous agreement to the summary."""

    def __init__(self, draft: dict):
        super().__init__(
            "The customer's latest message is not a clear yes, so nothing was saved. Do not say it was. "
            "Ask them to reply yes, or answer their question."
        )
        self.draft = draft


def _customer_words(db: Session, conversation_id: uuid.UUID) -> str:
    return " ".join(db.scalars(
        select(Message.content).where(Message.conversation_id == conversation_id, Message.role == "user")
    )).casefold()


def _name_was_said(name: str, said: str) -> bool:
    words = re.findall(r"\w+", name.casefold())
    spoken = set(re.findall(r"\w+", said))
    return bool(words) and all(word in spoken for word in words)


def _phone_was_said(phone: str, said: str) -> bool:
    """Compare the last nine digits, so "0300 1234567" matches "+923001234567"."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 7:
        return bool(digits) and digits in re.sub(r"\D", "", said)  # too short: let validation explain
    return digits[-9:] in re.sub(r"\D", "", said)


def when_text(day: date, at: time) -> str:
    return f"{day.strftime('%A')} {day.day} {day.strftime('%B %Y')} at {at.strftime('%I:%M %p').lstrip('0')}"


def _summary(action: str, vehicle_name: str, name: str, phone: str, day: date, at: time) -> dict:
    return {
        "action": action,
        "vehicle": vehicle_name,
        "customer_name": name,
        "contact_number": phone,
        "preferred_date": day.isoformat(),
        "preferred_time": at.strftime("%H:%M"),
        "when": when_text(day, at),
    }


def outcome(request: TestDriveRequest, action: str, already: bool = False) -> dict:
    return {
        **_summary(action, request.vehicle.display_name, request.customer_name, request.contact_number,
                   request.preferred_date, request.preferred_time),
        "request_id": str(request.id),
        "reference": request.reference,
        "vehicle_id": str(request.vehicle_id),
        "status": request.status,
        "already_submitted": already,
    }


def _conversation(db: Session, conversation_id: uuid.UUID | None, lock: bool = False) -> Conversation:
    conversation = db.get(Conversation, conversation_id, with_for_update=lock) if conversation_id else None
    if conversation is None:
        raise BadRequestError("There is no conversation to book from.")
    return conversation


def _find_own(db: Session, conversation: Conversation, reference: str | None,
              vehicle_id: str | None = None) -> TestDriveRequest | None:
    open_requests = [r for r in td.requests_for_customer(db, conversation) if r.status in td.OPEN_STATUSES]
    if reference:
        wanted = reference.strip().upper()
        match = next((r for r in open_requests if r.reference == wanted), None)
        if match is None:
            raise NotFoundError(f"There is no open test-drive request with reference {wanted} for this customer.")
        return match
    return next((r for r in open_requests if str(r.vehicle_id) == str(vehicle_id)), None)


def prepare(db: Session, conversation_id: uuid.UUID | None, details: dict, default_phone: str = "",
            now: datetime | None = None) -> tuple[str, dict]:
    """Validate a new or changed booking. Returns ("draft", summary), or
    ("existing", outcome) when exactly this request is already saved."""
    conversation = _conversation(db, conversation_id)
    given = {k: str(details.get(k) or "").strip() for k in
             ("vehicle_id", "customer_name", "contact_number", "preferred_date", "preferred_time")}
    existing = _find_own(db, conversation, str(details.get("request_reference") or "") or None,
                         given["vehicle_id"])
    if existing:  # only the details that change need to be given
        given["vehicle_id"] = given["vehicle_id"] or str(existing.vehicle_id)
        given["customer_name"] = given["customer_name"] or existing.customer_name
        given["contact_number"] = given["contact_number"] or existing.contact_number
        given["preferred_date"] = given["preferred_date"] or existing.preferred_date.isoformat()
        given["preferred_time"] = given["preferred_time"] or existing.preferred_time.strftime("%H:%M")
    # The model may only pass a name or number the customer actually wrote (never invent one).
    known_names = {existing.customer_name} if existing else set()
    known_phones = {p for p in (default_phone, existing.contact_number if existing else "") if p}
    said = _customer_words(db, conversation.id)
    if given["customer_name"] not in known_names and not _name_was_said(given["customer_name"], said):
        given["customer_name"] = existing.customer_name if existing else ""
    if given["contact_number"] not in known_phones and not _phone_was_said(given["contact_number"], said):
        given["contact_number"] = existing.contact_number if existing else ""
    given["contact_number"] = given["contact_number"] or default_phone
    if not given["vehicle_id"]:
        raise BadRequestError("Which car is the test drive for? Search the inventory and ask the customer.")

    # Check each detail that was given, so a bad value is reported before we ask for the rest.
    td.bookable_vehicle(db, given["vehicle_id"])
    if given["customer_name"]:
        td.normalise_name(given["customer_name"])
    if given["contact_number"]:
        td.normalise_phone(given["contact_number"])
    if given["preferred_date"]:
        td.parse_date(given["preferred_date"])
    if given["preferred_time"]:
        td.parse_time(given["preferred_time"])
    missing = [label for key, label in FIELD_LABELS.items() if not given[key]]
    if missing:
        raise BadRequestError("Still needed: " + ", ".join(missing) + ". Ask for one of these at a time.")

    slot = td.validate_details(db, **given, now=now)
    duplicate = td.find_duplicate(db, slot, conversation.id)
    if duplicate:
        td.require_owner(db, duplicate, conversation)
    if duplicate and (existing is None or duplicate.id == existing.id) and \
            duplicate.customer_name == slot.customer_name and duplicate.contact_number == slot.contact_number:
        return "existing", outcome(duplicate, "new", already=True)

    draft = _summary("change" if existing else "new", slot.vehicle.display_name, slot.customer_name,
                     slot.contact_number, slot.preferred_date, slot.preferred_time)
    draft["vehicle_id"] = str(slot.vehicle.id)
    draft["vehicle_availability"] = slot.vehicle.availability
    draft["created_at"] = datetime.now(timezone.utc).isoformat()
    if existing:
        draft["request_id"] = str(existing.id)
        draft["reference"] = existing.reference
        draft["currently"] = f"{existing.vehicle.display_name}, {when_text(existing.preferred_date, existing.preferred_time)}"
    return "draft", draft


def prepare_cancellation(db: Session, conversation_id: uuid.UUID | None, reference: str | None) -> dict:
    conversation = _conversation(db, conversation_id)
    if reference:
        request = _find_own(db, conversation, reference)
    else:
        open_requests = [r for r in td.requests_for_customer(db, conversation) if r.status in td.OPEN_STATUSES]
        if not open_requests:
            raise NotFoundError("This customer has no open test-drive request to cancel.")
        if len(open_requests) > 1:
            raise BadRequestError("There is more than one open request: ask which one and pass its reference.")
        request = open_requests[0]
    draft = _summary("cancel", request.vehicle.display_name, request.customer_name, request.contact_number,
                     request.preferred_date, request.preferred_time)
    draft.update(vehicle_id=str(request.vehicle_id), request_id=str(request.id),
                 reference=request.reference, created_at=datetime.now(timezone.utc).isoformat())
    return draft


def same_details(a: dict, b: dict) -> bool:
    keys = ("action", "vehicle_id", "customer_name", "contact_number", "preferred_date", "preferred_time", "request_id")
    return all(a.get(k) == b.get(k) for k in keys)


def confirm(db: Session, conversation_id: uuid.UUID | None, channel: str, now: datetime | None = None) -> dict:
    """Carry out the summary the customer has just agreed to."""
    # Lock the conversation so two quick "yes" messages cannot save twice.
    conversation = _conversation(db, conversation_id, lock=True)
    state = pending_state(db, conversation.id)
    if state is None:
        raise BadRequestError("No summary is waiting for confirmation. Prepare the booking and show it first.")
    kind, data = state
    if kind == "result":
        request = db.get(TestDriveRequest, uuid.UUID(data["request_id"]))
        if request is None:
            raise NotFoundError("That request no longer exists.")
        return outcome(request, data.get("action", "new"), already=True)

    if not is_clear_yes(latest_customer_text(db, conversation.id), data["action"]):
        raise NotAClearYes(data)
    if datetime.now(timezone.utc) - datetime.fromisoformat(data["created_at"]) > DRAFT_TTL:
        raise BadRequestError("That summary is out of date. Prepare it again and ask the customer to confirm.")

    if data["action"] == "new":
        request, created = td.create_test_drive_request(
            db, vehicle_id=data["vehicle_id"], customer_name=data["customer_name"],
            contact_number=data["contact_number"], preferred_date=data["preferred_date"],
            preferred_time=data["preferred_time"], channel=channel, conversation_id=conversation.id, now=now,
        )
        return outcome(request, "new", already=not created)

    request = db.get(TestDriveRequest, uuid.UUID(data["request_id"]))
    if request is not None:
        td.require_owner(db, request, conversation)
    if request is None or request.status not in td.OPEN_STATUSES:
        raise BadRequestError("That request is no longer open, so it cannot be changed. Offer to start a new one.")
    if data["action"] == "cancel":
        return outcome(td.cancel_request(db, request), "cancel")
    slot = td.validate_details(
        db, vehicle_id=data["vehicle_id"], customer_name=data["customer_name"],
        contact_number=data["contact_number"], preferred_date=data["preferred_date"],
        preferred_time=data["preferred_time"], now=now,
    )
    return outcome(td.change_request(db, request, slot), "change")


NO_HOURS_NOTE = ("We don't have showroom opening hours on file, so this is your preferred time: "
                 "the showroom team will confirm whether it works.")


def _lines(data: dict) -> str:
    return "\n".join(f"- {label}: {data[key]}" for label, key in
                     (("Car", "vehicle"), ("When", "when"), ("Name", "customer_name"), ("Phone", "contact_number")))


def describe_draft(draft: dict) -> str:
    """The summary the customer is asked to agree to, written from the stored details."""
    if draft["action"] == "cancel":
        return (f"You are about to cancel test-drive request {draft['reference']}.\n\n{_lines(draft)}\n\n"
                "Nothing is cancelled yet. Shall I cancel it? Please reply yes to cancel.")
    if draft["action"] == "change":
        head = (f"Here is the change to request {draft['reference']} (currently {draft['currently']}). "
                "Nothing has changed yet.")
        ask = "Shall I save this change? Reply yes, or tell me what else to change."
    else:
        head = "Here is your test-drive request. Nothing has been sent yet."
        ask = "Shall I send it? Reply yes, or tell me what to change."
    reserved = ("\n\nPlease note this car is currently marked as reserved."
                if draft.get("vehicle_availability") == "reserved" else "")
    return f"{head}\n\n{_lines(draft)}{reserved}\n\n{NO_HOURS_NOTE}\n\n{ask}"


def describe_outcome(result: dict) -> str:
    """What was actually saved, written from the database record."""
    if result["action"] == "cancel":
        return (f"Your test-drive request {result['reference']} for the {result['vehicle']} on "
                f"{result['when']} has been cancelled.")
    lead = "Your request was already received" if result["already_submitted"] else (
        "Your change has been saved" if result["action"] == "change" else "Your test-drive request has been received")
    return (f"{lead}.\n\n- Reference: {result['reference']}\n{_lines(result)}\n\n"
            "This is a request, not a confirmed appointment: the showroom team will contact you to confirm.")
