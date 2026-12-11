import uuid

from pydantic import ValidationError

from app.core.errors import BadRequestError
from app.schemas.vehicle import VehicleFilters
from app.services import vehicles as svc
from app.services.attachments import vehicle_gallery
from app.tools import ToolContext, register_tool

_ENUMS = {
    "transmission": ["automatic", "manual", "cvt", "dct", "other"],
    "fuel_type": ["petrol", "diesel", "hybrid", "plug_in_hybrid", "electric", "cng", "lpg", "other"],
    "condition": ["new", "used", "certified_pre_owned"],
    "availability": ["available", "reserved", "sold"],
}


def _uuid(value) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise BadRequestError("Unknown vehicle id. Use the vehicle_id returned by search_cars.") from None


def _remember(ctx: ToolContext, items: list[dict]) -> None:
    for item in items:
        ctx.vehicle_refs[item["vehicle_id"]] = item["name"]


@register_tool(
    "search_cars",
    "Search the showroom's current vehicle inventory. Use for any question about which cars are in stock, "
    "prices, budgets, makes, models, years, transmission or fuel type. Returns real database records only.",
    {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Optional free-text keywords, e.g. 'white SUV'."},
            "make": {"type": "string"},
            "model": {"type": "string"},
            "min_price": {"type": "number", "description": "Minimum price in the showroom currency."},
            "max_price": {"type": "number", "description": "Maximum price (budget) in the showroom currency."},
            "min_year": {"type": "integer"},
            "max_year": {"type": "integer"},
            "transmission": {"type": "string", "enum": _ENUMS["transmission"]},
            "fuel_type": {"type": "string", "enum": _ENUMS["fuel_type"]},
            "condition": {"type": "string", "enum": _ENUMS["condition"]},
            "body_type": {"type": "string", "description": "e.g. SUV, sedan, hatchback"},
            "limit": {"type": "integer", "description": "Maximum results (default 10)."},
        },
    },
)
def search_cars(ctx: ToolContext, args: dict) -> dict:
    try:
        filters = VehicleFilters(**{k: v for k, v in args.items() if v not in (None, "")})
    except ValidationError as exc:
        raise BadRequestError("Invalid search filters: " + "; ".join(e["msg"] for e in exc.errors()[:3])) from None
    results = [svc.vehicle_summary(v) for v in svc.search_vehicles(ctx.db, filters)]
    _remember(ctx, results)
    return {"count": len(results), "vehicles": results,
            "note": "No matching vehicles are in stock." if not results else None}


@register_tool(
    "get_car_details",
    "Get full details (price, specifications, description, availability) of one vehicle by its vehicle_id.",
    {"type": "object", "properties": {"vehicle_id": {"type": "string"}}, "required": ["vehicle_id"]},
)
def get_car_details(ctx: ToolContext, args: dict) -> dict:
    details = svc.vehicle_details(svc.get_vehicle(ctx.db, _uuid(args.get("vehicle_id"))))
    _remember(ctx, [details])
    return {"vehicle": details}


@register_tool(
    "compare_cars",
    "Compare 2 to 4 vehicles side by side using their vehicle_ids from search_cars.",
    {
        "type": "object",
        "properties": {"vehicle_ids": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 4}},
        "required": ["vehicle_ids"],
    },
)
def compare_cars(ctx: ToolContext, args: dict) -> dict:
    ids = list(dict.fromkeys(str(i) for i in (args.get("vehicle_ids") or [])))
    if not 2 <= len(ids) <= 4:
        raise BadRequestError("Provide between 2 and 4 different vehicle ids to compare.")
    found, missing = [], []
    for raw in ids:
        try:
            found.append(svc.vehicle_details(svc.get_vehicle(ctx.db, _uuid(raw))))
        except Exception:
            missing.append(raw)
    if len(found) < 2:
        raise BadRequestError("Fewer than two of these vehicles are in the current inventory.")
    _remember(ctx, found)
    return {"vehicles": found, "not_found": missing}


@register_tool(
    "check_availability",
    "Check whether one vehicle is currently available, reserved or sold.",
    {"type": "object", "properties": {"vehicle_id": {"type": "string"}}, "required": ["vehicle_id"]},
)
def check_availability(ctx: ToolContext, args: dict) -> dict:
    vehicle = svc.get_vehicle(ctx.db, _uuid(args.get("vehicle_id")))
    _remember(ctx, [svc.vehicle_summary(vehicle)])
    return {"vehicle_id": str(vehicle.id), "name": vehicle.display_name, "availability": vehicle.availability}


@register_tool(
    "show_car_photos",
    "Show the customer the photos of one vehicle (by vehicle_id). The photos are displayed below your "
    "reply automatically; never write image links or URLs yourself.",
    {"type": "object", "properties": {"vehicle_id": {"type": "string"}}, "required": ["vehicle_id"]},
)
def show_car_photos(ctx: ToolContext, args: dict) -> dict:
    vehicle = svc.get_vehicle(ctx.db, _uuid(args.get("vehicle_id")))
    _remember(ctx, [svc.vehicle_summary(vehicle)])
    gallery = vehicle_gallery(vehicle.display_name, list(vehicle.images or []))
    if gallery is None:
        return {"name": vehicle.display_name, "photos_shown": 0, "note": "This vehicle has no photos yet."}
    if all(a["title"] != gallery["title"] for a in ctx.attachments):
        ctx.attachments.append(gallery)
    return {"name": vehicle.display_name, "photos_shown": len(gallery["images"])}
