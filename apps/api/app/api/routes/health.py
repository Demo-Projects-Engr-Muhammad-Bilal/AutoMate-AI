import os

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.database.session import check_database
from app.services.images import cloudinary_config


def cloudinary_configured() -> bool:
    try:
        return cloudinary_config() is not None
    except Exception:
        return False

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> JSONResponse:
    """Liveness + dependency status. Returns 503 when the database is unreachable."""
    settings = get_settings()
    db_ok = check_database()
    llm_configured = settings.llm_provider == "mock" or bool(settings.gemini_api_key)
    body = {
        "status": "ok" if db_ok else "degraded",
        "environment": settings.app_env,
        "database": "ok" if db_ok else "unreachable",
        "llm_provider": settings.llm_provider,
        "llm_configured": llm_configured,
        # Which settings are present (never their values), to debug hosting dashboards.
        "image_uploads_configured": cloudinary_configured(),
        "whatsapp": {
            "receive_configured": settings.whatsapp_receive_configured,
            "send_configured": settings.whatsapp_send_configured,
            "graph_version": settings.whatsapp_graph_version,
            "allowlist_active": bool(settings.whatsapp_allowed_list),
        },
        "admin_auth": {
            "supabase_url_set": bool(settings.supabase_base_url),
            "supabase_url_valid": bool(settings.supabase_base_url and settings.supabase_base_url.startswith("https://")
                                       and ".supabase.co" in settings.supabase_base_url),
            "publishable_key_set": bool(settings.supabase_publishable_key),
            # Names (never values) of Supabase-like variables the process can see, with
            # "set"/"empty", to catch misnamed keys (e.g. a trailing space) or blank values.
            "env_seen": {repr(name): ("set" if value.strip() else "empty")
                         for name, value in os.environ.items() if "SUPABASE" in name.upper()},
        },
    }
    return JSONResponse(status_code=200 if db_ok else 503, content=body)
