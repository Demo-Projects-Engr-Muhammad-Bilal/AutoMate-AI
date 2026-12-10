"""Agent tool registry.

Business-critical operations (vehicle search, availability, test-drive requests,
knowledge-base retrieval) are implemented as backend tools that query the
database. The LLM decides when to call a tool; it never produces the data itself.

Sprint 1 ships no tools. Sprint 2 registers search_cars, get_car_details,
compare_cars, check_availability, create_test_drive_request and
search_knowledge_base here, and the agent graph binds them.
"""

from collections.abc import Callable

TOOLS: dict[str, Callable[..., object]] = {}


def register_tool(func: Callable[..., object]) -> Callable[..., object]:
    TOOLS[func.__name__] = func
    return func
