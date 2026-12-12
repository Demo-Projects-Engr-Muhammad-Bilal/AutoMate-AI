"""Inventory management routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.api.deps import Admin, DbSession, Manager
from app.schemas.vehicle import VehicleCreate, VehicleFilters, VehicleOut, VehicleUpdate
from app.services import vehicles as vsvc
from app.services.images import ImageStore, MAX_IMAGE_BYTES, get_image_store, validate_image

router = APIRouter()


@router.get("/vehicles", response_model=list[VehicleOut])
def admin_list_vehicles(admin: Admin, db: DbSession, filters: Annotated[VehicleFilters, Query()],
                        include_inactive: bool = True) -> list:
    filters = filters.model_copy(update={"limit": 50 if filters.limit == 10 else filters.limit, "include_sold": True})
    return vsvc.search_vehicles(db, filters, include_inactive=include_inactive)


@router.post("/vehicles", response_model=VehicleOut, status_code=201)
def admin_create_vehicle(payload: VehicleCreate, admin: Manager, db: DbSession):
    return vsvc.create_vehicle(db, payload)


@router.post("/vehicles/images", status_code=201)
async def admin_upload_vehicle_image(
    admin: Manager, store: Annotated[ImageStore, Depends(get_image_store)], file: Annotated[UploadFile, File()],
) -> dict:
    """Upload one image to Cloudinary; the returned URL is then saved on the vehicle."""
    data = await file.read(MAX_IMAGE_BYTES + 1)
    content_type = validate_image(data)
    return {"url": store.upload(data, content_type)}


@router.get("/vehicles/{vehicle_id}", response_model=VehicleOut)
def admin_get_vehicle(vehicle_id: uuid.UUID, admin: Admin, db: DbSession):
    return vsvc.get_vehicle(db, vehicle_id, include_inactive=True)


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleOut)
def admin_update_vehicle(vehicle_id: uuid.UUID, payload: VehicleUpdate, admin: Manager, db: DbSession):
    return vsvc.update_vehicle(db, vehicle_id, payload)


@router.post("/vehicles/{vehicle_id}/deactivate", response_model=VehicleOut)
def admin_deactivate_vehicle(vehicle_id: uuid.UUID, admin: Manager, db: DbSession):
    return vsvc.deactivate_vehicle(db, vehicle_id)
