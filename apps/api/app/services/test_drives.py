"""Test-drive request workflow. Requests start as "new"; only an admin changes the status."""

import re
import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BadRequestError, NotFoundError
from app.models.test_drive import TestDriveRequest
from app.models.vehicle import Vehicle
from app.schemas.test_drive import TestDriveUpdate

MAX_DAYS_AHEAD = 90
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
    """Validate and store a request. Returns (request, created). Repeated identical
    requests from the same conversation return the existing one instead of a duplicate."""
    try:
        vehicle_uuid = vehicle_id if isinstance(vehicle_id, uuid.UUID) else uuid.UUID(str(vehicle_id))
    except ValueError:
        raise BadRequestError("Unknown vehicle id. Search the inventory first.") from None
    vehicle = db.get(Vehicle, vehicle_uuid)
    if vehicle is None or not vehicle.is_active:
        raise NotFoundError("That vehicle is not in the current inventory.")
    if vehicle.availability == "sold":
        raise BadRequestError("That vehicle has been sold, so a test drive is not possible.")

    name = " ".join((customer_name or "").split())
    if not NAME_RE.fullmatch(name):
        raise BadRequestError("Please provide the customer's name (2 to 120 characters).")
    phone = normalise_phone(contact_number)
    day = parse_date(preferred_date)
    at = parse_time(preferred_time)
    validate_slot(day, at, now)

    if conversation_id is not None:
        existing = db.scalars(
            select(TestDriveRequest).where(
                TestDriveRequest.conversation_id == conversation_id,
                TestDriveRequest.vehicle_id == vehicle.id,
                TestDriveRequest.preferred_date == day,
                TestDriveRequest.preferred_time == at,
                TestDriveRequest.status == "new",
            )
        ).first()
        if existing:
            return existing, False

    request = TestDriveRequest(
        vehicle_id=vehicle.id,
        conversation_id=conversation_id,
        channel=channel,
        customer_name=name,
        contact_number=phone,
        preferred_date=day,
        preferred_time=at,
        status="new",
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    return request, True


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
