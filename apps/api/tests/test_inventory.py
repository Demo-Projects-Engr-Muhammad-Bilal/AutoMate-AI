"""Vehicle inventory: admin CRUD, public read API, search/filter and the agent tools."""

import uuid

from app.schemas.vehicle import VehicleFilters
from app.services import vehicles as svc
from app.tools import ToolContext, run_tool


def test_admin_creates_updates_and_deactivates_vehicle(client, admin_headers, make_vehicle):
    car = make_vehicle()
    assert car["is_active"] is True and car["availability"] == "available"
    assert float(car["price"]) == 5250000

    res = client.patch(f"/api/admin/vehicles/{car['id']}", json={"price": "5100000", "availability": "reserved"},
                       headers=admin_headers)
    assert res.status_code == 200
    assert float(res.json()["price"]) == 5100000 and res.json()["availability"] == "reserved"
    assert res.json()["make"] == "Toyota"  # untouched fields stay

    res = client.post(f"/api/admin/vehicles/{car['id']}/deactivate", headers=admin_headers)
    assert res.json()["is_active"] is False
    # Deactivated cars disappear from the public API but stay visible to admins.
    assert client.get(f"/api/vehicles/{car['id']}").status_code == 404
    assert client.get(f"/api/admin/vehicles/{car['id']}", headers=admin_headers).status_code == 200


def test_vehicle_validation(client, admin_headers, make_vehicle):
    from tests.conftest import VEHICLE

    bad = [
        {**VEHICLE, "price": "-1"},
        {**VEHICLE, "model_year": 1800},
        {**VEHICLE, "transmission": "warp"},
        {**VEHICLE, "make": ""},
        {**VEHICLE, "currency": "rupees"},
        {**VEHICLE, "images": ["javascript:alert(1)"]},
    ]
    for payload in bad:
        assert client.post("/api/admin/vehicles", json=payload, headers=admin_headers).status_code == 422
    car = make_vehicle()
    res = client.patch(f"/api/admin/vehicles/{car['id']}", json={"price": None}, headers=admin_headers)
    assert res.status_code == 400


def test_public_list_and_filters(client, make_vehicle):
    make_vehicle()
    make_vehicle(make="Honda", model="Civic", variant=None, price="7800000", model_year=2023, transmission="cvt")
    make_vehicle(make="Suzuki", model="Alto", variant="VXR", price="2900000", model_year=2021, transmission="manual",
                 body_type="Hatchback")
    make_vehicle(make="Kia", model="Sportage", price="8900000", availability="sold", body_type="SUV")

    names = lambda res: [v["make"] for v in res.json()]  # noqa: E731
    assert names(client.get("/api/vehicles")) == ["Suzuki", "Toyota", "Honda"]  # cheapest first, sold hidden
    assert names(client.get("/api/vehicles", params={"max_price": 6000000})) == ["Suzuki", "Toyota"]
    assert names(client.get("/api/vehicles", params={"make": "honda"})) == ["Honda"]
    assert names(client.get("/api/vehicles", params={"transmission": "manual"})) == ["Suzuki"]
    assert names(client.get("/api/vehicles", params={"min_year": 2022})) == ["Toyota", "Honda"]
    assert names(client.get("/api/vehicles", params={"availability": "sold"})) == ["Kia"]
    assert client.get("/api/vehicles", params={"min_price": 5, "max_price": 1}).status_code == 400


def test_free_text_search_matches_fields_and_drops_stopwords(db, make_vehicle):
    make_vehicle()
    make_vehicle(make="Suzuki", model="Alto", body_type="Hatchback", color="Red", price="2900000")
    found = svc.search_vehicles(db, VehicleFilters(query="do you have any red hatchback cars?"))
    assert [v.make for v in found] == ["Suzuki"]
    assert svc.search_vehicles(db, VehicleFilters(query="lamborghini")) == []
    make_vehicle(model="Yaris", variant=None)
    # Make + model: only the exact model, not every car of that make.
    assert [v.model for v in svc.search_vehicles(db, VehicleFilters(query="Toyota Corolla"))] == ["Corolla"]
    # Only stopwords: behaves like no text filter.
    assert len(svc.search_vehicles(db, VehicleFilters(query="show me available cars"))) == 3


def test_tools_return_database_values_only(db, make_vehicle):
    a = make_vehicle()
    b = make_vehicle(make="Honda", model="Civic", variant="Oriel", price="7800000", availability="reserved")
    ctx = ToolContext(db=db, channel="website")

    res = run_tool(ctx, "search_cars", {"max_price": 6000000})
    assert res["ok"] and res["count"] == 1
    assert res["vehicles"][0]["price"] == "PKR 5,250,000"
    assert res["vehicles"][0]["vehicle_id"] == a["id"]

    details = run_tool(ctx, "get_car_details", {"vehicle_id": b["id"]})
    assert details["vehicle"]["price"] == "PKR 7,800,000" and details["vehicle"]["availability"] == "reserved"

    cmp = run_tool(ctx, "compare_cars", {"vehicle_ids": [a["id"], b["id"]]})
    assert [v["make"] for v in cmp["vehicles"]] == ["Toyota", "Honda"]

    avail = run_tool(ctx, "check_availability", {"vehicle_id": b["id"]})
    assert avail["availability"] == "reserved"
    assert set(ctx.vehicle_refs) == {a["id"], b["id"]}


def test_tools_report_errors_instead_of_inventing(db, make_vehicle):
    car = make_vehicle()
    ctx = ToolContext(db=db, channel="website")
    assert run_tool(ctx, "search_cars", {"make": "Ferrari"}) | {"vehicles": []} == {
        "ok": True, "count": 0, "vehicles": [], "note": "No matching vehicles are in stock."}
    assert run_tool(ctx, "get_car_details", {"vehicle_id": str(uuid.uuid4())})["ok"] is False
    assert run_tool(ctx, "get_car_details", {"vehicle_id": "not-a-uuid"})["ok"] is False
    assert run_tool(ctx, "compare_cars", {"vehicle_ids": [car["id"]]})["ok"] is False
    assert run_tool(ctx, "search_cars", {"max_price": "cheap"})["ok"] is False
    assert run_tool(ctx, "no_such_tool", {})["ok"] is False


def test_chat_uses_inventory_tool_end_to_end(client, session_id, make_vehicle):
    make_vehicle()
    res = client.post("/api/chat", json={"message": "Which cars are available under budget?", "session_id": session_id})
    assert res.status_code == 200
    reply = res.json()["reply"]["content"]
    assert "search_cars" in reply and "PKR 5,250,000" in reply  # mock LLM reports the tool output verbatim
    assert "[reference:" not in reply
