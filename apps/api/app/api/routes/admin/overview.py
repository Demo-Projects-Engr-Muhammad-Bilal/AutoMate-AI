"""Admin dashboard figures."""

from fastapi import APIRouter

from app.api.deps import Admin, DbSession
from app.schemas.admin import Overview
from app.services.overview import build_overview

router = APIRouter()


@router.get("/overview", response_model=Overview)
def overview(admin: Admin, db: DbSession) -> Overview:
    return build_overview(db)
