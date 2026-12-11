"""Load the 10 demo cars from the local car dataset into the vehicle inventory.

The dataset gives make, model, body type, colour and photos only. Year, price,
transmission, fuel, condition, availability and mileage are DEMO values chosen
by the owner's instruction ("list demo price but market competitive") and every
listing says so in its description. Photos go to Cloudinary through the same
signed upload the admin dashboard uses, in file order (image1 = cover).

Re-running is safe: a car whose demo listing already exists is skipped.

Usage (from apps/api, with its .env):
    .venv/Scripts/python ../../scripts/seed_demo_vehicles.py <path-to-car-data>
"""

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))

from sqlalchemy import select  # noqa: E402

from app.database.session import get_session_factory  # noqa: E402
from app.models import Vehicle  # noqa: E402
from app.schemas.vehicle import VehicleCreate  # noqa: E402
from app.services.images import get_image_store, validate_image  # noqa: E402
from app.services.vehicles import create_vehicle  # noqa: E402

DEMO_NOTE = (
    "Demo listing: year, price, mileage, transmission, fuel, condition and availability are "
    "demo values, and the photos are demo images from third-party listings, not a specific "
    "showroom vehicle."
)

# folder: (year, price PKR, transmission, fuel, condition, availability, mileage km,
#          body type, colour, short description)
DEMO = {
    "car1": (2015, 4_150_000, "cvt", "hybrid", "used", "available", 78_000, "Hatchback", "Black",
             "Black Toyota Aqua compact hybrid hatchback."),
    "car2": (2019, 5_450_000, "automatic", "petrol", "used", "available", 64_000, "Sedan", "Black",
             "Black Toyota Corolla sedan, 11th-generation facelift design."),
    "car3": (2018, 6_350_000, "cvt", "petrol", "used", "available", 71_000, "Sedan", "Red",
             "Red 10th-generation Honda Civic."),
    "car4": (2019, 2_850_000, "cvt", "petrol", "used", "available", 42_000, "Hatchback", "Black",
             "Black Daihatsu Mira e:S kei hatchback, second-generation design."),
    "car5": (2021, 7_950_000, "automatic", "petrol", "used", "available", 38_000, "SUV", "White",
             "White Hyundai Tucson SUV, facelifted third-generation design."),
    "car6": (2016, 2_350_000, "automatic", "petrol", "used", "available", 67_000, "Hatchback", "White",
             "White Suzuki Alto kei hatchback, eighth-generation design."),
    "car7": (2018, 2_550_000, "automatic", "petrol", "used", "reserved", 49_000, "Hatchback", "Black",
             "Black Suzuki Alto kei hatchback, eighth-generation design."),
    "car8": (2022, 7_250_000, "cvt", "petrol", "used", "available", 26_000, "SUV", "Red",
             "Red Nissan Kicks compact crossover, facelifted design."),
    "car9": (2020, 3_450_000, "automatic", "petrol", "used", "available", 41_000, "Hatchback",
             "Dark blue-grey", "Dark blue-grey Kia Picanto hatchback, third-generation design."),
    "car10": (2022, 4_750_000, "cvt", "petrol", "used", "available", 31_000, "Sedan", "White",
              "White Toyota Yaris sedan."),
}


def read_car_txt(path: Path) -> dict[str, str]:
    fields = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


def _estimate(info: dict[str, str]) -> str:
    return info.get("Model year", "an unknown year").replace(" (approx., visual estimate)", "")


def main(root: Path) -> None:
    store = get_image_store()
    session_factory = get_session_factory()
    for folder, values in DEMO.items():
        year, price, trans, fuel, cond, avail, km, body, colour, blurb = values
        info = read_car_txt(root / folder / "car.txt")
        make, model = info["Make"], info["Model"]
        with session_factory() as db:
            exists = db.scalar(
                select(Vehicle.id).where(
                    Vehicle.make == make, Vehicle.model == model, Vehicle.model_year == year,
                    Vehicle.color == colour, Vehicle.description.like("%Demo listing%"),
                )
            )
            if exists:
                print(f"{folder}: already present, skipped")
                continue
            images = sorted((root / folder / "images").iterdir(), key=lambda p: p.name)
            urls = []
            for image in images:
                data = image.read_bytes()
                urls.append(store.upload(data, validate_image(data)))
            specs = info.get("Specifications", "").removeprefix("Visible in images only:").strip()
            vehicle = create_vehicle(db, VehicleCreate(
                make=make, model=model, model_year=year, price=Decimal(price),
                transmission=trans, fuel_type=fuel, condition=cond, availability=avail,
                mileage_km=km, body_type=body, color=colour,
                description=f"{blurb} Model year not confirmed: the photos suggest {_estimate(info)}. {DEMO_NOTE}",
                specifications={"Visible features": specs} if specs else {},
                images=urls,
            ))
            print(f"{folder}: inserted {make} {model} {year} with {len(urls)} images ({vehicle.id})")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
