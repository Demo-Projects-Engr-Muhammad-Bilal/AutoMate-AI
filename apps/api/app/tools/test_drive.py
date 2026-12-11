from app.models.conversation import Conversation
from app.services.test_drives import create_test_drive_request as create_request
from app.tools import ToolContext, register_tool


def _contact_number(ctx: ToolContext, given: str) -> str:
    """On WhatsApp the backend already knows the customer's number (never taken from the model)."""
    if given.strip() or ctx.channel != "whatsapp" or ctx.conversation_id is None:
        return given
    conv = ctx.db.get(Conversation, ctx.conversation_id)
    return f"+{conv.customer_ref}" if conv and conv.customer_ref else given


@register_tool(
    "create_test_drive_request",
    "Save a test-drive REQUEST for the showroom team to review. Call only after the customer has given "
    "their name, contact number, the vehicle (vehicle_id from search_cars), a preferred date (YYYY-MM-DD) and "
    "a preferred time (HH:MM, 24-hour). On WhatsApp the contact number may be left empty: the customer's "
    "WhatsApp number is used. This does NOT confirm a booking; staff will contact the customer.",
    {
        "type": "object",
        "properties": {
            "vehicle_id": {"type": "string"},
            "customer_name": {"type": "string"},
            "contact_number": {"type": "string"},
            "preferred_date": {"type": "string", "description": "YYYY-MM-DD"},
            "preferred_time": {"type": "string", "description": "HH:MM 24-hour"},
        },
        "required": ["vehicle_id", "customer_name", "preferred_date", "preferred_time"],
    },
)
def create_test_drive_request(ctx: ToolContext, args: dict) -> dict:
    request, created = create_request(
        ctx.db,
        vehicle_id=args.get("vehicle_id"),
        customer_name=args.get("customer_name", ""),
        contact_number=_contact_number(ctx, str(args.get("contact_number") or "")),
        preferred_date=args.get("preferred_date", ""),
        preferred_time=args.get("preferred_time", ""),
        channel=ctx.channel,
        conversation_id=ctx.conversation_id,
    )
    ctx.vehicle_refs[str(request.vehicle_id)] = request.vehicle.display_name
    return {
        "request_id": str(request.id),
        "status": request.status,
        "already_submitted": not created,
        "vehicle": request.vehicle.display_name,
        "preferred_date": request.preferred_date.isoformat(),
        "preferred_time": request.preferred_time.strftime("%H:%M"),
        "message": "Request saved with status 'new'. It is NOT a confirmed booking; the showroom team will contact the customer to confirm.",
    }
