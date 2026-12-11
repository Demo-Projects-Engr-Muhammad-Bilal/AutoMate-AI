"""Test-drive workflow: validation, persistence, duplicates, admin status management."""

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.core.errors import BadRequestError
from app.models import Conversation
from app.services.test_drives import normalise_phone, parse_time, validate_slot
from app.tools import ToolContext, run_tool

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=ZoneInfo("Asia/Karachi"))


def _future(days=2) -> str:
    return (datetime.now(ZoneInfo("Asia/Karachi")).date() + timedelta(days=days)).isoformat()


def test_slot_validation():
    validate_slot(NOW.date(), parse_time("11:00"), NOW)
    validate_slot(NOW.date() + timedelta(days=90), parse_time("09:00"), NOW)
    for day, at in [(NOW.date() - timedelta(days=1), "11:00"), (NOW.date(), "09:30"),
                    (NOW.date() + timedelta(days=91), "11:00")]:
        with pytest.raises(BadRequestError):
            validate_slot(day, parse_time(at), NOW)


def test_time_and_phone_parsing():
    assert parse_time("2:30 PM").strftime("%H:%M") == "14:30"
    assert parse_time("14:30").strftime("%H:%M") == "14:30"
    assert normalise_phone("+92 300-1234567") == "+923001234567"
    for bad in ("abc", "12", "+1 (555) 000-0000-0000-0000-00"):
        with pytest.raises(BadRequestError):
            normalise_phone(bad)
    with pytest.raises(BadRequestError):
        parse_time("teatime")


def _conversation(db) -> uuid.UUID:
    conv = Conversation(channel="website", customer_ref="s" * 20)
    db.add(conv)
    db.commit()
    return conv.id


def test_tool_saves_request_as_new_and_never_confirms(db, make_vehicle):
    car = make_vehicle()
    ctx = ToolContext(db=db, channel="website", conversation_id=_conversation(db))
    args = {"vehicle_id": car["id"], "customer_name": "Ali Khan", "contact_number": "0300 1234567",
            "preferred_date": _future(), "preferred_time": "15:00"}
    res = run_tool(ctx, "create_test_drive_request", args)
    assert res["ok"] and res["status"] == "new" and res["already_submitted"] is False
    assert "NOT a confirmed booking" in res["message"]

    again = run_tool(ctx, "create_test_drive_request", args)  # model retried the same call
    assert again["request_id"] == res["request_id"] and again["already_submitted"] is True


@pytest.mark.parametrize("override,fragment", [
    ({"preferred_date": "2020-01-01"}, "past"),
    ({"preferred_date": "next week"}, "YYYY-MM-DD"),
    ({"contact_number": "call me"}, "contact number"),
    ({"customer_name": "x"}, "name"),
    ({"vehicle_id": str(uuid.uuid4())}, "not in the current inventory"),
])
def test_tool_rejects_invalid_requests(db, make_vehicle, override, fragment):
    car = make_vehicle()
    ctx = ToolContext(db=db, channel="website", conversation_id=_conversation(db))
    args = {"vehicle_id": car["id"], "customer_name": "Ali Khan", "contact_number": "03001234567",
            "preferred_date": _future(), "preferred_time": "15:00", **override}
    res = run_tool(ctx, "create_test_drive_request", args)
    assert res["ok"] is False and fragment in res["error"]


def test_sold_or_inactive_vehicle_cannot_be_test_driven(db, client, admin_headers, make_vehicle):
    sold = make_vehicle(availability="sold")
    hidden = make_vehicle()
    client.post(f"/api/admin/vehicles/{hidden['id']}/deactivate", headers=admin_headers)
    ctx = ToolContext(db=db, channel="website")
    for car in (sold, hidden):
        res = run_tool(ctx, "create_test_drive_request", {
            "vehicle_id": car["id"], "customer_name": "Ali Khan", "contact_number": "03001234567",
            "preferred_date": _future(), "preferred_time": "15:00"})
        assert res["ok"] is False


def test_admin_lists_and_updates_requests(db, client, admin_headers, make_vehicle):
    car = make_vehicle()
    ctx = ToolContext(db=db, channel="whatsapp", conversation_id=_conversation(db))
    req = run_tool(ctx, "create_test_drive_request", {
        "vehicle_id": car["id"], "customer_name": "Sara Ahmed", "contact_number": "+923001112233",
        "preferred_date": _future(5), "preferred_time": "11:30"})

    listed = client.get("/api/admin/test-drives", headers=admin_headers).json()
    assert len(listed) == 1 and listed[0]["vehicle"]["display_name"] == "2022 Toyota Corolla Altis 1.6"
    assert listed[0]["channel"] == "whatsapp" and listed[0]["status"] == "new"

    res = client.patch(f"/api/admin/test-drives/{req['request_id']}",
                       json={"status": "confirmed", "admin_notes": "Called, confirmed for Friday"}, headers=admin_headers)
    assert res.status_code == 200 and res.json()["status"] == "confirmed"
    assert client.patch(f"/api/admin/test-drives/{req['request_id']}", json={"status": "maybe"},
                        headers=admin_headers).status_code == 422
    assert client.get("/api/admin/test-drives", params={"status": "new"}, headers=admin_headers).json() == []
