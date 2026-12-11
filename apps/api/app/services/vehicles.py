"""Vehicle inventory business logic, shared by the admin API, the public API and the agent tools."""

import re
import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models.vehicle import Vehicle
from app.schemas.vehicle import VehicleCreate, VehicleFilters, VehicleUpdate

STOPWORDS = {
    "a", "an", "and", "any", "are", "best", "budget", "buy", "can", "car", "cars", "cheap", "do", "for", "from",
    "good", "have", "i", "in", "is", "looking", "me", "my", "need", "of", "on", "or", "please", "show", "some",
    "something", "the", "to", "under", "up", "vehicle", "vehicles", "want", "what", "which", "with", "you",
    "your", "available", "stock", "price", "prices", "below", "above", "around", "about", "there", "get",
}


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 1 and t not in STOPWORDS]


def _haystack(v: Vehicle) -> str:
    fields = [v.make, v.model, v.variant, v.body_type, v.color, v.transmission, v.fuel_type, v.condition,
              str(v.model_year), v.description]
    return " ".join(f for f in fields if f).lower().replace("_", " ")


def format_price(price: Decimal, currency: str) -> str:
    amount = int(price) if price == int(price) else float(price)
    return f"{currency} {amount:,}"


# ---------- queries ----------------------------------------------------------------------

def get_vehicle(db: Session, vehicle_id: uuid.UUID, *, include_inactive: bool = False) -> Vehicle:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None or (not vehicle.is_active and not include_inactive):
        raise NotFoundError("Vehicle not found.")
    return vehicle


def search_vehicles(db: Session, filters: VehicleFilters, *, include_inactive: bool = False) -> list[Vehicle]:
    if filters.min_price is not None and filters.max_price is not None and filters.min_price > filters.max_price:
        raise BadRequestError("min_price cannot be greater than max_price.")
    stmt = select(Vehicle)
    if not include_inactive:
        stmt = stmt.where(Vehicle.is_active.is_(True))
    if filters.availability:
        stmt = stmt.where(Vehicle.availability == filters.availability)
    elif not filters.include_sold:
        stmt = stmt.where(Vehicle.availability != "sold")
    if filters.make:
        stmt = stmt.where(func.lower(Vehicle.make).contains(filters.make.strip().lower()))
    if filters.model:
        stmt = stmt.where(func.lower(Vehicle.model).contains(filters.model.strip().lower()))
    if filters.body_type:
        stmt = stmt.where(func.lower(Vehicle.body_type).contains(filters.body_type.strip().lower()))
    if filters.min_price is not None:
        stmt = stmt.where(Vehicle.price >= filters.min_price)
    if filters.max_price is not None:
        stmt = stmt.where(Vehicle.price <= filters.max_price)
    if filters.min_year is not None:
        stmt = stmt.where(Vehicle.model_year >= filters.min_year)
    if filters.max_year is not None:
        stmt = stmt.where(Vehicle.model_year <= filters.max_year)
    for column in ("transmission", "fuel_type", "condition"):
        value = getattr(filters, column)
        if value:
            stmt = stmt.where(getattr(Vehicle, column) == value)
    stmt = stmt.order_by(Vehicle.price.asc(), Vehicle.model_year.desc())
    vehicles = list(db.scalars(stmt).all())

    tokens = _tokens(filters.query or "")
    if tokens:
        scored = [(sum(1 for t in tokens if t in _haystack(v)), v) for v in vehicles]
        best = max((score for score, _ in scored), default=0)
        # Keep only the closest matches: "Toyota Corolla" should not also return every Toyota.
        vehicles = [v for score, v in scored if score > 0 and score == best]
    return vehicles[: filters.limit]


def count_vehicles(db: Session) -> dict:
    rows = db.execute(
        select(Vehicle.is_active, Vehicle.availability, func.count()).group_by(Vehicle.is_active, Vehicle.availability)
    ).all()
    out = {"active": 0, "inactive": 0, "available": 0, "reserved": 0, "sold": 0}
    for active, availability, n in rows:
        out["active" if active else "inactive"] += n
        if active:
            out[availability] += n
    return out


# ---------- admin mutations --------------------------------------------------------------

def create_vehicle(db: Session, data: VehicleCreate) -> Vehicle:
    payload = data.model_dump()
    payload["images"] = [str(u) for u in data.images]
    vehicle = Vehicle(**payload, is_active=True)
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle


def update_vehicle(db: Session, vehicle_id: uuid.UUID, data: VehicleUpdate) -> Vehicle:
    vehicle = get_vehicle(db, vehicle_id, include_inactive=True)
    changes = data.model_dump(exclude_unset=True)
    for required in ("make", "model", "model_year", "price", "currency", "transmission", "fuel_type", "condition",
                     "availability", "mileage_km", "specifications", "images", "is_active"):
        if required in changes and changes[required] is None:
            raise BadRequestError(f"{required} cannot be empty.")
    if "images" in changes:
        changes["images"] = [str(u) for u in changes["images"]]
    for key, value in changes.items():
        setattr(vehicle, key, value)
    db.commit()
    db.refresh(vehicle)
    return vehicle


def deactivate_vehicle(db: Session, vehicle_id: uuid.UUID) -> Vehicle:
    return update_vehicle(db, vehicle_id, VehicleUpdate(is_active=False))


# ---------- customer-facing views (used by the agent tools) -------------------------------

def _listing_note(v: Vehicle) -> str | None:
    """Tell the model when a listing is a demo or its year is only an estimate, so it says so."""
    text = v.description or ""
    notes = [s.strip() + "." for s in text.split(".") if "not confirmed" in s or "Demo listing" in s]
    return " ".join(notes)[:300] or None


def vehicle_summary(v: Vehicle) -> dict:
    return {
        "vehicle_id": str(v.id),
        "name": v.display_name,
        "make": v.make,
        "model": v.model,
        "variant": v.variant,
        "model_year": v.model_year,
        "price": format_price(v.price, v.currency),
        "transmission": v.transmission,
        "fuel_type": v.fuel_type,
        "body_type": v.body_type,
        "mileage_km": v.mileage_km,
        "condition": v.condition,
        "color": v.color,
        "availability": v.availability,
        "listing_note": _listing_note(v),
    }


def vehicle_details(v: Vehicle) -> dict:
    return {
        **vehicle_summary(v),
        "description": v.description,
        "specifications": v.specifications or {},
        # Photo URLs are not given to the model; show_car_photos attaches them to the reply.
        "photo_count": len(v.images or []),
        "photos_note": "Call show_car_photos to display these photos in the chat." if v.images else None,
    }
