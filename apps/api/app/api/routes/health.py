from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.database.session import check_database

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
    }
    return JSONResponse(status_code=200 if db_ok else 503, content=body)
