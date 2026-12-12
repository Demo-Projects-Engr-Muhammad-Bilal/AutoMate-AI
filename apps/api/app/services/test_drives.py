"""Test-drive request workflow. Requests start as "new"; only an admin changes the status."""

import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import String, cast, func, or_, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.models.conversation import Conversation
from app.models.test_drive import TestDriveRequest
from app.models.vehicle import Vehicle
from app.schemas.test_drive import TestDriveUpdate

MAX_DAYS_AHEAD = 90
# A request in one of these states is still live: the customer can change or cancel it.
OPEN_STATUSES = ("new", "contacted", "confirmed")
NAME_RE = re.compile(r"^[^\d<>{}\[\]\/@#$%^*=+|~`]{2,120}$")


def showroom_now() -> datetime:
    return datetime.now(ZoneInfo(get_settings().showroom_timezone))


def normalise_phone(raw: str) -> str:
    raw = (raw or "").strip()
    if not re.fullmatch(r"\+?[\d\s\-().]{7,25}", raw):
        raise BadRequestError("Please provide a valid contact number (digits, optionally starting with +).")
    digits = re.sub(r"\D", "", raw)
    if not 7 <= len(digits) <= 15:
        raise BadRequestError("Please provide a valid contact number with 7 to 15 digits.")
    return ("+" if raw.startswith("+") else "") + digits


def parse_date(raw: str | date) -> date:
    if isinstance(raw, date):
        return raw
    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError:
        raise BadRequestError("Preferred date must be a calendar date in YYYY-MM-DD format.") from None


def parse_time(raw: str | time) -> time:
    if isinstance(raw, time):
        return raw.replace(second=0, microsecond=0)
    text = str(raw).strip().upper().replace(".", "")
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I %p", "%I:%M%p", "%I%p"):
        try:
            return datetime.strptime(text, fmt).time().replace(second=0)
        except ValueError:
            continue
    raise BadRequestError("Preferred time must be a time such as 14:30 or 2:30 PM.")


def validate_slot(preferred_date: date, preferred_time: time, now: datetime | None = None) -> None:
    now = now or showroom_now()
    today = now.date()
    if preferred_date < today:
        raise BadRequestError("The preferred date is in the past. Please choose today or a later date.")
    if preferred_date > today + timedelta(days=MAX_DAYS_AHEAD):
        raise BadRequestError(f"Please choose a date within the next {MAX_DAYS_AHEAD} days.")
    if preferred_date == today and preferred_time <= now.time().replace(tzinfo=None):
        raise BadRequestError("That time has already passed today. Please choose a later time.")


@dataclass(frozen=True)
class Slot:
    """One validated set of booking details."""

    vehicle: Vehicle
    customer_name: str
    contact_number: str
    preferred_date: date
    preferred_time: time


def bookable_vehicle(db: Session, vehicle_id: uuid.UUID | str) -> Vehicle:
    try:
        vehicle_uuid = vehicle_id if isinstance(vehicle_id, uuid.UUID) else uuid.UUID(str(vehicle_id))
    except ValueError:
        raise BadRequestError("Unknown vehicle id. Search the inventory first.") from None
    vehicle = db.get(Vehicle, vehicle_uuid)
    if vehicle is None or not vehicle.is_active:
        raise NotFoundError("That vehicle is not in the current inventory.")
    if vehicle.availability == "sold":
        raise BadRequestError("That vehicle has been sold, so a test drive is not possible.")
    return vehicle


def normalise_name(raw: str) -> str:
    name = " ".join((raw or "").split())
    if not NAME_RE.fullmatch(name):
        raise BadRequestError("Please provide the customer's name (2 to 120 characters).")
    return name


def validate_details(
    db: Session,
    *,
    vehicle_id: uuid.UUID | str,
    customer_name: str,
    contact_number: str,
    preferred_date: str | date,
    preferred_time: str | time,
    now: datetime | None = None,
) -> Slot:
    vehicle = bookable_vehicle(db, vehicle_id)
    name = normalise_name(customer_name)
    phone = normalise_phone(contact_number)
    day = parse_date(preferred_date)
    at = parse_time(preferred_time)
    validate_slot(day, at, now)
    return Slot(vehicle, name, phone, day, at)


def find_duplicate(db: Session, slot: Slot, conversation_id: uuid.UUID | None) -> TestDriveRequest | None:
    """An open request for the same car and time from this conversation or this phone number."""
    same_customer = TestDriveRequest.contact_number == slot.contact_number
    if conversation_id is not None:
        same_customer = or_(same_customer, TestDriveRequest.conversation_id == conversation_id)
    return db.scalars(
        select(TestDriveRequest).where(
            same_customer,
            TestDriveRequest.vehicle_id == slot.vehicle.id,
            TestDriveRequest.preferred_date == slot.preferred_date,
            TestDriveRequest.preferred_time == slot.preferred_time,
            TestDriveRequest.status.in_(OPEN_STATUSES),
        )
    ).first()


def create_test_drive_request(
    db: Session,
    *,
    vehicle_id: uuid.UUID | str,
    customer_name: str,
    contact_number: str,
    preferred_date: str | date,
    preferred_time: str | time,
    channel: str,
    conversation_id: uuid.UUID | None = None,
    now: datetime | None = None,
) -> tuple[TestDriveRequest, bool]:
    """Validate and store a request. Returns (request, created). A repeated identical
    request returns the existing one instead of a duplicate."""
    slot = validate_details(
        db, vehicle_id=vehicle_id, customer_name=customer_name, contact_number=contact_number,
        preferred_date=preferred_date, preferred_time=preferred_time, now=now,
    )
    _lock_slot(db, slot)
    existing = find_duplicate(db, slot, conversation_id)
    if existing:
        conversation = db.get(Conversation, conversation_id) if conversation_id else None
        if conversation is not None:
            require_owner(db, existing, conversation)
        return existing, False

    request = TestDriveRequest(
        id=_new_id(db),
        vehicle_id=slot.vehicle.id,
        conversation_id=conversation_id,
        channel=channel,
        customer_name=slot.customer_name,
        contact_number=slot.contact_number,
        preferred_date=slot.preferred_date,
        preferred_time=slot.preferred_time,
        status="new",
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    return request, True


def _lock_slot(db: Session, slot: Slot) -> None:
    """Serialise identical bookings from different conversations until commit (PostgreSQL)."""
    if db.get_bind().dialect.name != "postgresql":
        return
    key = f"{slot.vehicle.id}|{slot.contact_number}|{slot.preferred_date}|{slot.preferred_time}"
    db.execute(text("select pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": key})


def _new_id(db: Session) -> uuid.UUID:
    """A request id whose short reference no other request has."""
    while True:
        candidate = uuid.uuid4()
        clash = db.scalar(select(func.count()).select_from(TestDriveRequest)
                          .where(cast(TestDriveRequest.id, String).like(candidate.hex[:8] + "%")))
        if not clash:
            return candidate


def require_owner(db: Session, request: TestDriveRequest, conversation: Conversation) -> None:
    """A customer only ever sees or changes requests from their own session or number."""
    origin = db.get(Conversation, request.conversation_id) if request.conversation_id else None
    own = origin is not None and (
        origin.id == conversation.id
        or (bool(conversation.customer_ref) and origin.channel == conversation.channel
            and origin.customer_ref == conversation.customer_ref)
    )
    if not own:
        raise ConflictError("A test drive for this car at that time is already requested with this phone number. "
                            "The showroom team will contact that number; offer a different time or a human.")


def requests_for_customer(db: Session, conversation: Conversation) -> list[TestDriveRequest]:
    """Requests made by this customer on this channel (never anyone else's)."""
    own = select(Conversation.id).where(Conversation.id == conversation.id)
    if conversation.customer_ref:
        own = select(Conversation.id).where(
            Conversation.channel == conversation.channel, Conversation.customer_ref == conversation.customer_ref
        )
    stmt = (
        select(TestDriveRequest)
        .where(TestDriveRequest.conversation_id.in_(own))
        .order_by(TestDriveRequest.created_at.desc())
        .limit(10)
    )
    return list(db.scalars(stmt).unique().all())


def _add_note(request: TestDriveRequest, note: str) -> None:
    request.admin_notes = f"{request.admin_notes}\n{note}".strip()[-2000:] if request.admin_notes else note


def change_request(db: Session, request: TestDriveRequest, slot: Slot) -> TestDriveRequest:
    """Apply a customer's change. The request goes back to "new" so staff confirm it again."""
    was = (f"{request.vehicle.display_name} on {request.preferred_date.isoformat()} at "
           f"{request.preferred_time.strftime('%H:%M')} (status: {request.status})")
    request.vehicle = slot.vehicle
    request.customer_name, request.contact_number = slot.customer_name, slot.contact_number
    request.preferred_date, request.preferred_time = slot.preferred_date, slot.preferred_time
    request.status = "new"
    _add_note(request, f"Changed by the customer in chat. Was: {was}.")
    db.commit()
    db.refresh(request)
    return request


def cancel_request(db: Session, request: TestDriveRequest) -> TestDriveRequest:
    _add_note(request, f"Cancelled by the customer in chat (status was {request.status}).")
    request.status = "cancelled"
    db.commit()
    db.refresh(request)
    return request


def list_test_drives(db: Session, status: str | None = None, limit: int = 100, offset: int = 0) -> list[TestDriveRequest]:
    stmt = select(TestDriveRequest).order_by(TestDriveRequest.created_at.desc()).limit(limit).offset(offset)
    if status:
        stmt = stmt.where(TestDriveRequest.status == status)
    return list(db.scalars(stmt).unique().all())


def update_test_drive(db: Session, request_id: uuid.UUID, data: TestDriveUpdate) -> TestDriveRequest:
    request = db.get(TestDriveRequest, request_id)
    if request is None:
        raise NotFoundError("Test-drive request not found.")
    changes = data.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] is None:
        raise BadRequestError("status cannot be empty.")
    for key, value in changes.items():
        setattr(request, key, value)
    db.commit()
    db.refresh(request)
    return request


def count_by_status(db: Session) -> dict[str, int]:
    rows = db.execute(select(TestDriveRequest.status, func.count()).group_by(TestDriveRequest.status)).all()
    return {status: n for status, n in rows}
