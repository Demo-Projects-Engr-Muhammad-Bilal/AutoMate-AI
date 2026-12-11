from app.services.embeddings import get_embedding_client
from app.services.knowledge import search_knowledge
from app.tools import ToolContext, register_tool


@register_tool(
    "search_knowledge_base",
    "Search the showroom's uploaded documents (brochures, FAQs, policies, terms). Use for questions about "
    "showroom policies, warranties, services, opening hours, financing terms or anything not in the inventory.",
    {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
)
def search_knowledge_base(ctx: ToolContext, args: dict) -> dict:
    embedder = (ctx.embedder_factory or get_embedding_client)()
    passages = search_knowledge(ctx.db, embedder, str(args.get("query", "")))
    return {
        "passages": passages,
        "note": None if passages else "No relevant information was found in the showroom documents.",
    }
