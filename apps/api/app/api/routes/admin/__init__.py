"""Admin API. Every route except login/refresh requires a verified Supabase admin session."""

from fastapi import APIRouter

from app.api.routes.admin import auth, documents, overview, test_drives, vehicles

router = APIRouter(prefix="/api/admin", tags=["admin"])
for module in (auth, overview, vehicles, test_drives, documents):
    router.include_router(module.router)
