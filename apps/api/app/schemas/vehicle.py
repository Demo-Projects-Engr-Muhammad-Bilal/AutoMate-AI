import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

Transmission = Literal["automatic", "manual", "cvt", "dct", "other"]
FuelType = Literal["petrol", "diesel", "hybrid", "plug_in_hybrid", "electric", "cng", "lpg", "other"]
Condition = Literal["new", "used", "certified_pre_owned"]
Availability = Literal["available", "reserved", "sold"]


def _cloudinary_only(urls):
    if urls is None:
        return urls
    for url in urls:
        if url.scheme != "https" or url.host != "res.cloudinary.com":
            raise ValueError("Vehicle images must be uploaded through the dashboard (Cloudinary URLs only)")
    return urls


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = " ".join(value.split())
    return value or None


class VehicleBase(BaseModel):
    make: str = Field(min_length=1, max_length=60)
    model: str = Field(min_length=1, max_length=60)
    variant: str | None = Field(default=None, max_length=80)
    model_year: int = Field(ge=1950, le=2100)
    price: Decimal = Field(ge=0, le=Decimal("999999999999.99"), decimal_places=2)
    currency: str = Field(default="PKR", pattern=r"^[A-Z]{3}$")
    transmission: Transmission
    fuel_type: FuelType
    body_type: str | None = Field(default=None, max_length=30)
    mileage_km: int = Field(default=0, ge=0, le=5_000_000)
    condition: Condition
    color: str | None = Field(default=None, max_length=40)
    description: str | None = Field(default=None, max_length=5000)
    specifications: dict[str, str | int | float | bool] = Field(default_factory=dict, max_length=60)
    availability: Availability = "available"
    images: list[HttpUrl] = Field(default_factory=list, max_length=12)

    @field_validator("make", "model", "variant", "body_type", "color", mode="before")
    @classmethod
    def tidy(cls, value):
        return _clean(value) if isinstance(value, str) else value

    @field_validator("images")
    @classmethod
    def images_from_cloudinary(cls, value):
        return _cloudinary_only(value)

    @field_validator("specifications")
    @classmethod
    def limit_spec_sizes(cls, value: dict) -> dict:
        for key, item in value.items():
            if not key.strip() or len(key) > 60 or (isinstance(item, str) and len(item) > 300):
                raise ValueError("Specification names must be 1-60 characters and values at most 300 characters")
        return value


class VehicleCreate(VehicleBase):
    pass


class VehicleUpdate(BaseModel):
    """Partial update: only the fields sent are changed."""

    make: str | None = Field(default=None, min_length=1, max_length=60)
    model: str | None = Field(default=None, min_length=1, max_length=60)
    variant: str | None = Field(default=None, max_length=80)
    model_year: int | None = Field(default=None, ge=1950, le=2100)
    price: Decimal | None = Field(default=None, ge=0, le=Decimal("999999999999.99"), decimal_places=2)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    transmission: Transmission | None = None
    fuel_type: FuelType | None = None
    body_type: str | None = Field(default=None, max_length=30)
    mileage_km: int | None = Field(default=None, ge=0, le=5_000_000)
    condition: Condition | None = None
    color: str | None = Field(default=None, max_length=40)
    description: str | None = Field(default=None, max_length=5000)
    specifications: dict[str, str | int | float | bool] | None = None
    availability: Availability | None = None
    images: list[HttpUrl] | None = Field(default=None, max_length=12)
    is_active: bool | None = None

    @field_validator("make", "model", "variant", "body_type", "color", mode="before")
    @classmethod
    def tidy(cls, value):
        return _clean(value) if isinstance(value, str) else value

    @field_validator("images")
    @classmethod
    def images_from_cloudinary(cls, value):
        return _cloudinary_only(value)


class VehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    make: str
    model: str
    variant: str | None
    model_year: int
    price: Decimal
    currency: str
    transmission: str
    fuel_type: str
    body_type: str | None
    mileage_km: int
    condition: str
    color: str | None
    description: str | None
    specifications: dict
    availability: str
    images: list[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class VehicleFilters(BaseModel):
    query: str | None = Field(default=None, max_length=200)
    make: str | None = Field(default=None, max_length=60)
    model: str | None = Field(default=None, max_length=60)
    min_price: Decimal | None = Field(default=None, ge=0)
    max_price: Decimal | None = Field(default=None, ge=0)
    min_year: int | None = Field(default=None, ge=1950, le=2100)
    max_year: int | None = Field(default=None, ge=1950, le=2100)
    transmission: Transmission | None = None
    fuel_type: FuelType | None = None
    condition: Condition | None = None
    body_type: str | None = Field(default=None, max_length=30)
    availability: Availability | None = None
    include_sold: bool = False
    limit: int = Field(default=10, ge=1, le=50)
