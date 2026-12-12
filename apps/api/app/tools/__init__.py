"""Agent tool registry.

Business-critical operations are backend tools that query or write the database.
The LLM chooses a tool and its arguments; the data always comes from here. Tools
receive the conversation context (`ToolContext`) from the backend, never from the
model, so a tool can only act on the conversation it was called from.
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.services.llm import ToolSpec

logger = logging.getLogger(__name__)


@dataclass
class ToolContext:
    db: Session
    channel: str
    conversation_id: uuid.UUID | None = None
    embedder_factory: Callable[[], object] | None = None
    # Filled while tools run, persisted with the assistant message for audit / later turns.
    vehicle_refs: dict[str, str] = field(default_factory=dict)
    actions: list[dict] = field(default_factory=list)
    # Structured content shown with the reply (e.g. vehicle photo galleries).
    attachments: list[dict] = field(default_factory=list)
    # Test-drive booking state for this reply (see services.bookings).
    booking_draft: dict | None = None
    booking_prepared: bool = False
    booking_result: dict | None = None


@dataclass(frozen=True)
class Tool:
    spec: ToolSpec
    handler: Callable[[ToolContext, dict], dict]


TOOLS: dict[str, Tool] = {}


def register_tool(name: str, description: str, parameters: dict):
    def decorator(func: Callable[[ToolContext, dict], dict]):
        TOOLS[name] = Tool(ToolSpec(name, description, parameters), func)
        return func

    return decorator


def tool_specs() -> list[ToolSpec]:
    from app.tools import handover, inventory, knowledge, memory, test_drive  # noqa: F401  (register)

    return [t.spec for t in TOOLS.values()]


def run_tool(ctx: ToolContext, name: str, args: dict) -> dict:
    """Run a tool and always return a JSON-able dict. Failures are reported to the model
    as {"ok": false, "error": ...} so it can never claim a failed action succeeded."""
    tool_specs()
    tool = TOOLS.get(name)
    if tool is None:
        return {"ok": False, "error": f"Unknown tool {name}."}
    try:
        result = tool.handler(ctx, args or {})
        ok = result.get("ok", True) is not False
        ctx.actions.append({"tool": name, "ok": ok})
        return {"ok": ok, **result}
    except AppError as exc:
        ctx.db.rollback()
        ctx.actions.append({"tool": name, "ok": False})
        return {"ok": False, "error": exc.message}
    except (ValueError, TypeError) as exc:
        ctx.db.rollback()
        ctx.actions.append({"tool": name, "ok": False})
        logger.info("Tool %s rejected arguments: %s", name, type(exc).__name__)
        return {"ok": False, "error": "Invalid arguments for this tool."}
    except Exception:
        ctx.db.rollback()
        ctx.actions.append({"tool": name, "ok": False})
        logger.exception("Tool %s failed", name)
        return {"ok": False, "error": "The system could not complete this action right now."}
