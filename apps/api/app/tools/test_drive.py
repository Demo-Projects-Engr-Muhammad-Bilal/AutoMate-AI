from app.models.conversation import Conversation
from app.services import bookings
from app.services import test_drives as td
from app.tools import ToolContext, register_tool

_WAIT = ("Show this summary to the customer and ask them to confirm it. Nothing has been saved yet. "
         "Call confirm_test_drive only after their next message agrees.")


def _whatsapp_number(ctx: ToolContext) -> str:
    """On WhatsApp the backend already knows the customer's number (never taken from the model)."""
    if ctx.channel != "whatsapp" or ctx.conversation_id is None:
        return ""
    conv = ctx.db.get(Conversation, ctx.conversation_id)
    return f"+{conv.customer_ref}" if conv and conv.customer_ref else ""


def _store_draft(ctx: ToolContext, draft: dict) -> dict:
    """Keep the summary with this reply. An unchanged summary the customer has already
    seen stays confirmable now; a new or edited one needs a new customer message."""
    state = bookings.pending_state(ctx.db, ctx.conversation_id)
    seen = state is not None and state[0] == "draft" and bookings.same_details(state[1], draft)
    # A new or edited summary is shown to the customer with this reply and replaces any other.
    ctx.booking_draft = None if seen else draft
    if not seen:
        ctx.booking_prepared = True
    ctx.vehicle_refs[draft["vehicle_id"]] = draft["vehicle"]
    public = {k: v for k, v in draft.items() if k not in ("created_at", "request_id")}
    note = ("The customer has already seen this summary. If their latest message agrees, call "
            "confirm_test_drive now." if seen else _WAIT)
    return {"saved": False, "summary": public, "next_step": note}


@register_tool(
    "prepare_test_drive",
    "Check the details of a new or changed test-drive request and build the summary the customer must "
    "confirm. Saves nothing. Call it when the customer wants to book or change a test drive, passing every "
    "detail you know so far; the reply says what is still missing. To change an existing request, pass its "
    "reference and only the details that change. On WhatsApp leave contact_number empty to use their number.",
    {
        "type": "object",
        "properties": {
            "vehicle_id": {"type": "string", "description": "From search_cars."},
            "customer_name": {"type": "string"},
            "contact_number": {"type": "string"},
            "preferred_date": {"type": "string", "description": "YYYY-MM-DD"},
            "preferred_time": {"type": "string", "description": "HH:MM 24-hour"},
            "request_reference": {"type": "string", "description": "TD-XXXXXXXX of the request being changed."},
        },
    },
)
def prepare_test_drive(ctx: ToolContext, args: dict) -> dict:
    kind, data = bookings.prepare(ctx.db, ctx.conversation_id, args, default_phone=_whatsapp_number(ctx))
    if kind == "existing":
        ctx.booking_result = data
        return {"saved": True, "request": data, "next_step": "Tell the customer this request is already saved."}
    return _store_draft(ctx, data)


@register_tool(
    "prepare_test_drive_cancellation",
    "Build the summary for cancelling one of this customer's test-drive requests. Cancels nothing until "
    "the customer confirms.",
    {"type": "object", "properties": {"request_reference": {"type": "string"}}},
)
def prepare_test_drive_cancellation(ctx: ToolContext, args: dict) -> dict:
    draft = bookings.prepare_cancellation(ctx.db, ctx.conversation_id, str(args.get("request_reference") or "") or None)
    return _store_draft(ctx, draft)


@register_tool(
    "confirm_test_drive",
    "Save, change or cancel exactly what the last summary showed. Call only when the customer's latest "
    "message clearly agrees to that summary. If they changed anything, call prepare_test_drive instead.",
    {"type": "object", "properties": {}},
)
def confirm_test_drive(ctx: ToolContext, args: dict) -> dict:
    if ctx.booking_prepared:
        return {"ok": False, "error": "The customer has not seen this summary yet. Show it and wait for their reply."}
    try:
        result = bookings.confirm(ctx.db, ctx.conversation_id, ctx.channel)
    except bookings.NotAClearYes as exc:
        ctx.booking_draft = exc.draft  # show the same summary again
        raise
    ctx.booking_result, ctx.booking_draft = result, None
    ctx.vehicle_refs[result["vehicle_id"]] = result["vehicle"]
    note = ("The request is cancelled." if result["action"] == "cancel" else
            "Saved as a REQUEST with status 'new'. It is NOT a confirmed booking: the showroom team will "
            "contact the customer to confirm. Give them the reference.")
    return {"saved": True, "request": result, "message": note}


@register_tool(
    "get_test_drive_requests",
    "List this customer's own test-drive requests with their current status, for questions such as "
    "'is my test drive confirmed?' or before changing one.",
    {"type": "object", "properties": {}},
)
def get_test_drive_requests(ctx: ToolContext, args: dict) -> dict:
    conv = ctx.db.get(Conversation, ctx.conversation_id) if ctx.conversation_id else None
    requests = td.requests_for_customer(ctx.db, conv) if conv else []
    return {"requests": [
        {k: v for k, v in bookings.outcome(r, "new").items() if k not in ("action", "already_submitted", "request_id")}
        for r in requests
    ]}
