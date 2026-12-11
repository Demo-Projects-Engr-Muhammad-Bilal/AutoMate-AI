from app.core.errors import BadRequestError
from app.services.handover import request_handover
from app.tools import ToolContext, register_tool


@register_tool(
    "request_human_handover",
    "Flag this conversation for a human showroom team member. Use when the customer asks for a person, when "
    "required information is unavailable, when the request is outside what you can do, or when you cannot "
    "answer reliably.",
    {
        "type": "object",
        "properties": {"reason": {"type": "string", "description": "Short reason for the team."}},
        "required": ["reason"],
    },
)
def request_human_handover(ctx: ToolContext, args: dict) -> dict:
    if ctx.conversation_id is None:
        raise BadRequestError("No conversation to hand over.")
    conversation = request_handover(ctx.db, ctx.conversation_id, str(args.get("reason", "")))
    return {
        "status": conversation.status,
        "message": "The conversation is flagged for the showroom team, who will review it. Do not promise a "
                   "specific response time.",
    }
