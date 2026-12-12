"""Test-drive request management routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import Admin, DbSession
from app.schemas.test_drive import TestDriveOut, TestDriveStatus, TestDriveUpdate
from app.services import test_drives as td

router = APIRouter()


@router.get("/test-drives", response_model=list[TestDriveOut])
def admin_list_test_drives(admin: Admin, db: DbSession, status: TestDriveStatus | None = None,
                           limit: Annotated[int, Query(ge=1, le=200)] = 100,
                           offset: Annotated[int, Query(ge=0)] = 0) -> list:
    return td.list_test_drives(db, status, limit, offset)


@router.patch("/test-drives/{request_id}", response_model=TestDriveOut)
def admin_update_test_drive(request_id: uuid.UUID, payload: TestDriveUpdate, admin: Admin, db: DbSession):
    return td.update_test_drive(db, request_id, payload)
