import logging

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import limit_admin_requests, limit_public_reads
from app.api.routes import admin, admin_conversations, chat, health, vehicles, whatsapp
from app.core.body_limit import BodyLimitMiddleware
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.database.session import describe_database_url

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url=None if settings.app_env == "production" else "/docs",
        redoc_url=None,
        openapi_url=None if settings.app_env == "production" else "/openapi.json",
    )
    app.add_middleware(BodyLimitMiddleware)  # added first, so CORS headers also cover its 413
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
        expose_headers=["Retry-After"],
    )
    logging.getLogger("app").info(
        "Starting env=%s llm=%s gemini_key_set=%s supabase_auth=%s database: %s",
        settings.app_env,
        settings.llm_provider,
        bool(settings.gemini_api_key),
        bool(settings.supabase_base_url and settings.supabase_publishable_key),
        describe_database_url(settings.database_url),
    )
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(chat.router)
    app.include_router(vehicles.router, dependencies=[Depends(limit_public_reads)])
    app.include_router(admin.router, dependencies=[Depends(limit_admin_requests)])
    app.include_router(admin_conversations.router, dependencies=[Depends(limit_admin_requests)])
    app.include_router(whatsapp.router)
    return app


app = create_app()
