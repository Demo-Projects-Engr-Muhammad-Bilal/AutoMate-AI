from app.core.errors import BadRequestError
from app.models.conversation import Conversation
from app.services.memory import save_notes
from app.tools import ToolContext, register_tool


@register_tool(
    "save_customer_notes",
    "Remember this customer for next time. Call it when you learn something new and lasting about them: the name "
    "they like to be called, budget, the kind of car they want, cars they liked or rejected, preferred language or "
    "contact time. Send the complete updated notes (keep what is still true, drop what changed) as short lines. "
    "Never include phone, ID or payment numbers, passwords, or sensitive personal matters. Do not record bookings, "
    "prices or stock: those come from the database.",
    {
        "type": "object",
        "properties": {"notes": {"type": "string", "description": "All notes, at most 1000 characters."}},
        "required": ["notes"],
    },
)
def save_customer_notes(ctx: ToolContext, args: dict) -> dict:
    conversation = ctx.db.get(Conversation, ctx.conversation_id) if ctx.conversation_id else None
    if conversation is None or not conversation.customer_ref:
        raise BadRequestError("There is no customer to remember.")
    save_notes(ctx.db, conversation.channel, conversation.customer_ref, str(args.get("notes", "")))
    return {"saved": True}
