"""Vehicle photos are sent as structured attachments; previews are plain text."""

from app.services.attachments import markdown_to_plain, safe_attachments, strip_image_urls
from app.services.llm import LLMResponse, ToolCall, get_llm_client
from tests.test_agent_tools import ScriptedLLM

CDN = "https://res.cloudinary.com/demo/image/upload/v1/automate-ai/vehicles/"


def _photos_chat(app, client, session_id, car, text):
    llm = ScriptedLLM(
        LLMResponse(tool_calls=[ToolCall("c1", "show_car_photos", {"vehicle_id": car["id"]})]),
        LLMResponse(text=text),
    )
    app.dependency_overrides[get_llm_client] = lambda: llm
    res = client.post("/api/chat", json={"message": "Can u provide me images of this car?", "session_id": session_id})
    assert res.status_code == 200, res.text
    return llm, res.json()


def test_photos_come_from_the_requested_vehicle_as_a_gallery(app, client, session_id, make_vehicle):
    corolla = make_vehicle(images=[CDN + "c1.webp", CDN + "c2.webp"])
    alto = make_vehicle(make="Suzuki", model="Alto", variant=None, model_year=2018, images=[CDN + "a1.webp"])

    llm, body = _photos_chat(app, client, session_id, alto, "Here are the photos:\n\n* [View Photo 1](" + CDN + "a1.webp)")
    reply = body["reply"]
    assert reply["attachments"] == [{"type": "vehicle_gallery", "title": "2018 Suzuki Alto",
                                     "images": [{"url": CDN + "a1.webp", "alt": "2018 Suzuki Alto - Photo 1"}]}]
    assert "res.cloudinary.com" not in reply["content"] and reply["content"] == "Here are the photos:"
    # The model is told how many photos were shown, never the URLs.
    assert "res.cloudinary.com" not in str(llm.seen[1][1][-1].result)
    assert corolla["id"] not in str(reply)

    # Reloading the conversation keeps the gallery.
    conv = client.get(f"/api/conversations/{body['conversation_id']}", params={"session_id": session_id}).json()
    assert conv["messages"][1]["attachments"] == reply["attachments"]


def test_vehicle_without_photos_attaches_nothing(app, client, session_id, make_vehicle):
    car = make_vehicle()
    _, body = _photos_chat(app, client, session_id, car, "Sorry, this car has no photos yet.")
    assert body["reply"]["attachments"] == []


def test_car_details_do_not_expose_photo_urls(app, client, session_id, make_vehicle):
    car = make_vehicle(images=[CDN + "x.webp"])
    from app.tools import ToolContext, run_tool
    from app.database.session import get_session_factory

    with get_session_factory()() as db:
        res = run_tool(ToolContext(db=db, channel="website"), "get_car_details", {"vehicle_id": car["id"]})
    assert res["ok"] and res["vehicle"]["photo_count"] == 1 and "images" not in res["vehicle"]


def test_stored_attachments_are_revalidated():
    raw = [{"type": "vehicle_gallery", "title": "Car", "images": [
        {"url": "javascript:alert(1)", "alt": "x"}, {"url": "http://res.cloudinary.com/a.jpg", "alt": "x"},
        {"url": "https://evil.example/a.jpg", "alt": "x"}, {"url": CDN + "ok.jpg", "alt": "Car - Photo 1"}]},
        {"type": "script", "title": "x", "images": []}, "junk"]
    assert safe_attachments(raw) == [{"type": "vehicle_gallery", "title": "Car",
                                      "images": [{"url": CDN + "ok.jpg", "alt": "Car - Photo 1"}]}]


def test_strip_image_urls_keeps_other_text():
    text = "Photos:\n\n* [View Photo 1](" + CDN + "a.webp)\n* ![p](" + CDN + "b.webp)\n\nWant a test drive?"
    assert strip_image_urls(text) == "Photos:\n\nWant a test drive?"


def test_admin_preview_is_plain_text(client, session_id, admin_headers):
    assert markdown_to_plain("**Finding a car:** see *Monday* and [docs](https://x.y)\n* item") == \
        "Finding a car: see Monday and docs item"
    client.post("/api/chat", json={"message": "**bold** hello", "session_id": session_id})
    rows = client.get("/api/admin/conversations", headers=admin_headers).json()
    assert "**" not in rows[0]["last_message"]


def test_old_messages_with_photo_links_render_as_a_gallery(client, session_id, db):
    """Replies saved before the fix had '[View Photo n](url)' links in their text."""
    from app.models import Conversation, Message

    conv = Conversation(channel="website", customer_ref=session_id)
    db.add(conv)
    db.flush()
    db.add(Message(conversation_id=conv.id, role="user", content="Can u provide me images of this car?", meta={}))
    db.add(Message(conversation_id=conv.id, role="assistant", meta={"vehicle_refs": {"x": "2019 Toyota Corolla"}},
                   content="Here are some photos of the 2019 Toyota Corolla:\n\n* [View Photo 1](" + CDN + "1.webp)\n"
                           "* [View Photo 2](" + CDN + "2.webp)\n\nWould you like a test drive?"))
    db.commit()
    msg = client.get(f"/api/conversations/{conv.id}", params={"session_id": session_id}).json()["messages"][1]
    assert "View Photo" not in msg["content"] and "cloudinary" not in msg["content"]
    assert msg["content"].endswith("Would you like a test drive?")
    assert msg["attachments"][0]["title"] == "2019 Toyota Corolla"
    assert [i["alt"] for i in msg["attachments"][0]["images"]] == ["2019 Toyota Corolla - Photo 1", "2019 Toyota Corolla - Photo 2"]


def test_search_results_flag_unconfirmed_years(make_vehicle, db):
    from app.services.vehicles import get_vehicle, vehicle_summary
    import uuid
    car = make_vehicle(description="Black sedan. Model year not confirmed: the photos suggest 2017-2020. Demo listing: x")
    note = vehicle_summary(get_vehicle(db, uuid.UUID(car["id"])))["listing_note"]
    assert "2017-2020" in note and "Demo listing" in note
    assert vehicle_summary(get_vehicle(db, uuid.UUID(make_vehicle()["id"])))["listing_note"] is None
