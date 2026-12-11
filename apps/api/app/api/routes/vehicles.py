"""Public, read-only inventory API (active vehicles only)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession
from app.schemas.vehicle import VehicleFilters, VehicleOut
from app.services import vehicles as svc

router = APIRouter(prefix="/api/vehicles", tags=["vehicles"])


@router.get("", response_model=list[VehicleOut])
def list_vehicles(db: DbSession, filters: Annotated[VehicleFilters, Query()]) -> list:
    return svc.search_vehicles(db, filters)


@router.get("/{vehicle_id}", response_model=VehicleOut)
def get_vehicle(vehicle_id: uuid.UUID, db: DbSession):
    return svc.get_vehicle(db, vehicle_id)


@router.get("/{vehicle_id}/availability")
def vehicle_availability(vehicle_id: uuid.UUID, db: DbSession) -> dict:
    vehicle = svc.get_vehicle(db, vehicle_id)
    return {"vehicle_id": str(vehicle.id), "availability": vehicle.availability}
