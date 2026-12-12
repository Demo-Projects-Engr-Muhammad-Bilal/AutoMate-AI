"""WhatsApp channel: webhook security, shared agent, persistence, dedupe, photos, handover, statuses."""

import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.core.config import get_settings
from app.database.session import get_session_factory
from app.integrations.whatsapp import CloudAPIClient, WhatsAppSendError, get_whatsapp_sender
from app.models import Conversation, Message, TestDriveRequest, WhatsAppMessage
from app.services import whatsapp as wa_service
from app.services.llm import LLMResponse, ToolCall, get_llm_client
from app.services.whatsapp import FAILURE_REPLY, UNSUPPORTED_REPLY, split_text, to_whatsapp_text
from tests.test_agent_tools import ScriptedLLM

SECRET = "test-app-secret"
VERIFY = "test-verify-token"
WA_ID = "923001234567"
CDN = "https://res.cloudinary.com/demo/image/upload/v1/automate-ai/vehicles/"


class FakeSender:
    def __init__(self, fail: bool = False):
        self.sent: list[tuple] = []
        self.fail = fail

    def _id(self):
        if self.fail:
            raise WhatsAppSendError("Recipient not in allowed list (code 131030, HTTP 400)", code=131030)
        return f"wamid.out.{len(self.sent)}.{uuid.uuid4().hex[:6]}"

    def send_text(self, to, body):
        wamid = self._id()
        self.sent.append(("text", to, body, wamid))
        return wamid

    def send_image(self, to, link, caption=None):
        wamid = self._id()
        self.sent.append(("image", to, link, caption, wamid))
        return wamid


@pytest.fixture(autouse=True)
def isolate_whatsapp_settings(monkeypatch):
    """Tests must not depend on real WhatsApp credentials in a developer's apps/api/.env."""
    for name in ("ACCESS_TOKEN", "PHONE_NUMBER_ID", "VERIFY_TOKEN", "APP_SECRET", "ALLOWED_NUMBERS"):
        monkeypatch.setenv(f"WHATSAPP_{name}", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def wa_env(monkeypatch):
    monkeypatch.setenv("WHATSAPP_APP_SECRET", SECRET)
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", VERIFY)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def sender(app):
    fake = FakeSender()
    app.dependency_overrides[get_whatsapp_sender] = lambda: fake
    return fake


def payload(text=None, wamid=None, wa_id=WA_ID, kind="text", statuses=None):
    value = {"messaging_product": "whatsapp", "metadata": {"phone_number_id": "123"},
             "contacts": [{"wa_id": wa_id, "profile": {"name": "Test Customer"}}]}
    if text is not None or kind != "text":
        msg = {"from": wa_id, "id": wamid or f"wamid.in.{uuid.uuid4().hex}", "timestamp": "1796990000", "type": kind}
        if kind == "text":
            msg["text"] = {"body": text}
        else:
            msg[kind] = {"id": "media-1"}
        value["messages"] = [msg]
    if statuses:
        value["statuses"] = statuses
    return {"object": "whatsapp_business_account", "entry": [{"id": "waba", "changes": [{"field": "messages", "value": value}]}]}


def post(client, body, secret=SECRET, signature=None):
    raw = json.dumps(body).encode()
    sig = signature if signature is not None else "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return client.post("/api/whatsapp/webhook", content=raw,
                       headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig})


# ---------- webhook verification and signatures ----------------------------------------------

def test_verification_handshake(client, wa_env):
    ok = client.get("/api/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": VERIFY, "hub.challenge": "1158201444"})
    assert ok.status_code == 200 and ok.text == "1158201444"
    bad = client.get("/api/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "x"})
    assert bad.status_code == 403


def test_not_configured_is_refused(client):
    assert client.get("/api/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "1"}).status_code == 503
    assert post(client, payload("hi")).status_code == 503


def test_unsigned_or_wrongly_signed_events_are_rejected(client, wa_env, sender, db):
    assert post(client, payload("hi"), signature="").status_code == 401
    assert post(client, payload("hi"), secret="other-secret").status_code == 401
    assert post(client, payload("hi"), signature="sha256=deadbeef").status_code == 401
    assert db.query(Message).count() == 0 and sender.sent == []


# ---------- inbound -> shared agent -> outbound --------------------------------------------------

def test_text_message_is_answered_by_the_shared_agent_and_persisted(client, wa_env, sender, db):
    res = post(client, payload("Hello there", wamid="wamid.in.1"))
    assert res.status_code == 200 and res.json()["queued"] == 1
    conv = db.query(Conversation).one()
    assert conv.channel == "whatsapp" and conv.customer_ref == WA_ID
    assert [(m.role, m.content[:30]) for m in conv.messages][0] == ("user", "Hello there")
    assert conv.messages[1].role == "assistant"
    assert len(sender.sent) == 1 and sender.sent[0][0] == "text" and sender.sent[0][1] == WA_ID
    rows = {r.direction: r for r in db.query(WhatsAppMessage)}
    assert rows["inbound"].status == "processed" and rows["inbound"].conversation_id == conv.id
    assert rows["outbound"].status == "accepted" and rows["outbound"].message_id == conv.messages[1].id


def test_duplicate_webhook_deliveries_are_processed_once(client, wa_env, sender, db):
    body = payload("Any SUVs?", wamid="wamid.in.dup")
    assert post(client, body).json()["queued"] == 1
    again = post(client, body).json()
    assert again["queued"] == 0 and again["duplicates"] == 1
    assert db.query(Message).filter(Message.role == "user").count() == 1 and len(sender.sent) == 1


def test_same_number_keeps_one_conversation_until_closed(client, wa_env, sender, db, admin_headers):
    post(client, payload("first"))
    post(client, payload("second"))
    conv = db.query(Conversation).one()
    assert len(conv.messages) == 4
    client.patch(f"/api/admin/conversations/{conv.id}", json={"status": "closed"}, headers=admin_headers)
    post(client, payload("after closing"))
    db.expire_all()
    assert db.query(Conversation).count() == 2


def test_whatsapp_conversation_is_not_readable_through_the_website_api(client, wa_env, sender, db):
    post(client, payload("hello"))
    conv = db.query(Conversation).one()
    assert client.get(f"/api/conversations/{conv.id}", params={"session_id": WA_ID + "000000"}).status_code == 404


def test_vehicle_photos_are_sent_as_images(app, client, wa_env, sender, make_vehicle, db):
    car = make_vehicle(images=[CDN + "1.webp", CDN + "2.webp"])
    llm = ScriptedLLM(
        LLMResponse(tool_calls=[ToolCall("c1", "show_car_photos", {"vehicle_id": car["id"]})]),
        LLMResponse(text="Here are the photos of the **2022 Toyota Corolla Altis 1.6**:\n\n* [View Photo 1](" + CDN + "1.webp)"),
    )
    app.dependency_overrides[get_llm_client] = lambda: llm
    post(client, payload("Can u provide me images of this car?"))
    kinds = [s[0] for s in sender.sent]
    assert kinds == ["text", "image", "image"]
    assert sender.sent[0][2] == "Here are the photos of the *2022 Toyota Corolla Altis 1.6*:"
    assert [s[2] for s in sender.sent[1:]] == [CDN + "1.webp", CDN + "2.webp"]
    assert sender.sent[1][3] == "2022 Toyota Corolla Altis 1.6 - Photo 1"


def test_vehicle_answers_use_the_database(client, wa_env, sender, make_vehicle):
    make_vehicle()
    post(client, payload("Which cars do you have in stock?"))
    assert "5,250,000" in sender.sent[0][2]  # mock agent reports the search_cars tool output verbatim


def test_human_handover_from_whatsapp(client, wa_env, sender, db, admin_headers):
    post(client, payload("I want to talk to a human"))
    conv = db.query(Conversation).one()
    assert conv.status == "handover" and conv.handover_requested_at is not None
    queue = client.get("/api/admin/conversations", params={"status": "handover", "channel": "whatsapp"}, headers=admin_headers).json()
    assert [c["id"] for c in queue] == [str(conv.id)] and queue[0]["customer_ref"] == WA_ID


def test_test_drive_on_whatsapp_uses_the_customers_number(app, client, wa_env, sender, make_vehicle, db):
    car = make_vehicle()
    from datetime import date, timedelta
    day = (date.today() + timedelta(days=3)).isoformat()
    llm = ScriptedLLM(
        LLMResponse(tool_calls=[ToolCall("c1", "prepare_test_drive", {
            "vehicle_id": car["id"], "customer_name": "Ali", "preferred_date": day, "preferred_time": "11:00"})]),
        LLMResponse(text="Shall I send this request?"),
        LLMResponse(tool_calls=[ToolCall("c2", "confirm_test_drive", {})]),
        LLMResponse(text="Your request has been received."),
    )
    app.dependency_overrides[get_llm_client] = lambda: llm
    post(client, payload("Book it for Ali"))
    assert db.query(TestDriveRequest).count() == 0  # a summary is not a booking
    post(client, payload("Yes please", wamid="wamid.SECOND"))
    req = db.query(TestDriveRequest).one()
    assert req.contact_number == "+" + WA_ID and req.channel == "whatsapp" and req.status == "new"
    assert req.reference in sender.sent[-1][2]


def test_non_text_messages_get_a_polite_reply(client, wa_env, sender, db):
    post(client, payload(kind="image"))
    assert sender.sent[0][2] == UNSUPPORTED_REPLY
    assert db.query(Message).count() == 0
    assert db.query(WhatsAppMessage).filter_by(direction="inbound").one().status == "ignored"


def test_ai_failure_sends_an_apology(app, client, wa_env, sender, db):
    from app.core.errors import AIServiceUnavailableError

    class Broken:
        name = "broken"

        def generate(self, *a, **k):
            raise AIServiceUnavailableError()

    app.dependency_overrides[get_llm_client] = lambda: Broken()
    post(client, payload("hello"))
    assert sender.sent[0][2] == FAILURE_REPLY
    assert db.query(WhatsAppMessage).filter_by(direction="inbound").one().status == "error"
    assert db.query(Message).filter_by(role="user").count() == 1  # the customer's message is kept


def test_send_failure_is_recorded(app, client, wa_env, db):
    app.dependency_overrides[get_whatsapp_sender] = lambda: FakeSender(fail=True)
    post(client, payload("hello"))
    out = db.query(WhatsAppMessage).filter_by(direction="outbound").one()
    assert out.status == "failed" and "131030" in out.error
    assert db.query(WhatsAppMessage).filter_by(direction="inbound").one().status == "error"


def test_sending_not_configured_is_recorded(app, client, wa_env, db):
    app.dependency_overrides[get_whatsapp_sender] = lambda: None
    post(client, payload("hello"))
    assert db.query(WhatsAppMessage).filter_by(direction="outbound").one().error == "Sending is not configured"


def test_allowlist_ignores_other_numbers(client, wa_env, sender, db, monkeypatch):
    monkeypatch.setenv("WHATSAPP_ALLOWED_NUMBERS", "+923009999999")
    get_settings.cache_clear()
    post(client, payload("hello"))
    assert sender.sent == [] and db.query(Message).count() == 0
    assert db.query(WhatsAppMessage).one().status == "ignored"


# ---------- delivery statuses ---------------------------------------------------------------------

def test_delivery_statuses_update_and_show_in_admin(client, wa_env, sender, db, admin_headers):
    post(client, payload("hello"))
    wamid = sender.sent[0][3]
    for status in ("delivered", "sent", "read"):  # "sent" arrives late and must not move it back
        post(client, payload(statuses=[{"id": wamid, "status": status, "recipient_id": WA_ID}]))
    db.expire_all()
    assert db.get(WhatsAppMessage, wamid).status == "read"
    conv = db.query(Conversation).one()
    detail = client.get(f"/api/admin/conversations/{conv.id}", headers=admin_headers).json()
    assert detail["messages"][1]["metadata"]["whatsapp_delivery"] == "read"

    post(client, payload(statuses=[{"id": wamid, "status": "failed", "errors": [{"code": 131047, "title": "Re-engagement message"}]}]))
    db.expire_all()
    row = db.get(WhatsAppMessage, wamid)
    assert row.status == "failed" and "131047" in row.error


# ---------- formatting and API client ------------------------------------------------------------

def test_markdown_is_converted_to_whatsapp_formatting():
    md = "## Opening hours\n\n* **Monday:** 10:00 – 19:00\n* *Friday:* closed\n\nSee [guide](https://x.y/g)."
    assert to_whatsapp_text(md) == "*Opening hours*\n\n• *Monday:* 10:00 – 19:00\n• _Friday:_ closed\n\nSee guide (https://x.y/g)."


def test_long_replies_are_split():
    parts = split_text("a" * 3000 + "\n\n" + "b" * 3000, limit=4000)
    assert [len(p) for p in parts] == [3000, 3000]


def test_cloud_api_client_retries_transient_errors(monkeypatch):
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append((url, json, headers))
        if len(calls) == 1:
            return httpx.Response(503, json={"error": {"message": "busy", "code": 2}})
        return httpx.Response(200, json={"messages": [{"id": "wamid.ok"}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    client = CloudAPIClient("token-x", "12345", "v24.0", backoff_seconds=0)
    assert client.send_text(WA_ID, "hi") == "wamid.ok"
    assert len(calls) == 2 and calls[0][0] == "https://graph.facebook.com/v24.0/12345/messages"
    assert calls[0][1]["to"] == WA_ID and calls[0][1]["text"]["body"] == "hi"
    assert calls[0][2]["Authorization"] == "Bearer token-x"


def test_cloud_api_client_does_not_retry_client_errors(monkeypatch):
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append(1)
        return httpx.Response(400, json={"error": {"message": "Invalid parameter", "code": 100}})

    monkeypatch.setattr(httpx, "post", fake_post)
    with pytest.raises(WhatsAppSendError) as exc:
        CloudAPIClient("t", "1", backoff_seconds=0).send_image(WA_ID, CDN + "a.webp", "cap")
    assert len(calls) == 1 and exc.value.code == 100 and "token" not in str(exc.value).lower()


REAL_PAYLOAD = {  # shape of a real Meta delivery (extra fields such as user_id and from_logical_id)
    "object": "whatsapp_business_account",
    "entry": [{"id": "1469596758662284", "changes": [{"field": "messages", "value": {
        "messaging_product": "whatsapp",
        "metadata": {"display_phone_number": "15556409833", "phone_number_id": "1558099314049900"},
        "contacts": [{"profile": {"name": "someone"}, "wa_id": "923182073587", "user_id": "PK.1637399748146153",
                      "country_code": "PK"}],
        "messages": [{"from": "923182073587", "from_user_id": "PK.1637399748146153",
                      "id": "wamid.HBgMOTIzMTgyMDczNTg3FQIAEhgWM0VCMEFCMkM3RDJDQ0QxQTMxQ0I3NwA=",
                      "timestamp": "1797010977", "text": {"body": "Test 123"}, "from_logical_id": "1207171080439",
                      "type": "text",
                      "internal_1p_only_data": {"account_context": {"waac_id": "1215662817554464",
                                                                    "cs_id": "1558099314049900"}}}]}}]}],
}


def test_real_meta_payload_shape_is_processed(client, wa_env, sender, db):
    res = post(client, REAL_PAYLOAD)
    assert res.status_code == 200 and res.json()["queued"] == 1
    conv = db.query(Conversation).one()
    assert conv.customer_ref == "923182073587" and conv.messages[0].content == "Test 123"
    assert sender.sent and sender.sent[0][1] == "923182073587"
    # the same delivery again (Meta retry) does not trigger a second reply
    assert post(client, REAL_PAYLOAD).json()["duplicates"] == 1 and len(sender.sent) == 1


def test_webhook_logs_receipt_without_secrets(client, wa_env, sender, caplog):
    import logging

    with caplog.at_level(logging.INFO):
        post(client, REAL_PAYLOAD)
        post(client, REAL_PAYLOAD, signature="sha256=00")
    text = caplog.text
    assert "webhook POST received" in text and "webhook accepted: messages=1" in text and "invalid signature" in text
    assert SECRET not in text and VERIFY not in text


def test_messages_left_unanswered_by_a_restart_get_one_apology(db):
    now = datetime.now(timezone.utc)
    for wamid, status, age in [("stuck", "processing", 10), ("fresh", "processing", 0),
                               ("done", "processed", 10), ("ancient", "received", 60 * 30)]:
        db.add(WhatsAppMessage(wa_message_id=wamid, direction="inbound", wa_id=WA_ID, kind="text",
                               status=status, created_at=now - timedelta(minutes=age)))
    db.commit()
    fake = FakeSender()
    assert wa_service.recover_interrupted(get_session_factory(), fake) == 1
    assert wa_service.recover_interrupted(get_session_factory(), fake) == 0
    assert [s[1] for s in fake.sent] == [WA_ID] and "try again" in fake.sent[0][2]
    db.expire_all()
    assert db.get(WhatsAppMessage, "stuck").status == "error"
    assert db.get(WhatsAppMessage, "fresh").status == "processing"
