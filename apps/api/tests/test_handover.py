"""Unified human handover: AI pause, claim/assign/release/resolve/resume, admin replies on both channels."""

import uuid

import pytest

from app.database.session import get_session_factory
from app.integrations.whatsapp import get_whatsapp_sender
from app.models import AdminUser, Conversation, Message, WhatsAppMessage
from app.services.auth import AdminPrincipal
from app.services.handover import claim, request_handover
from app.services.llm import LLMResponse, get_llm_client
from tests.conftest import make_token
from tests.test_whatsapp import FakeSender, WA_ID, isolate_whatsapp_settings, payload, post, sender, wa_env  # noqa: F401


def api(path: str = "") -> str:
    return f"/api/admin/conversations{path}"


def new_admin(db, role="agent", email=None) -> dict:
    user_id = uuid.uuid4()
    db.add(AdminUser(user_id=user_id, email=email or f"{role}-{user_id.hex[:6]}@example.com", role=role))
    db.commit()
    return {"Authorization": f"Bearer {make_token(user_id)}"}


def chat(client, session_id, text, conversation_id=None):
    body = {"message": text, "session_id": session_id}
    if conversation_id:
        body["conversation_id"] = conversation_id
    return client.post("/api/chat", json=body)


@pytest.fixture
def website_conv(client, session_id):
    first = chat(client, session_id, "Hello").json()
    return first["conversation_id"]


# ---------- the AI stops while a person handles the conversation ---------------------------------

def test_ai_is_silent_after_handover_is_requested(client, session_id, website_conv, db):
    request_handover(db, uuid.UUID(website_conv), "Wants a person")
    res = chat(client, session_id, "Are you there?", website_conv)
    assert res.status_code == 200
    assert res.json()["reply"] is None and res.json()["status"] == "handover"
    msgs = db.query(Message).filter(Message.conversation_id == uuid.UUID(website_conv)).all()
    assert [m.role for m in msgs] == ["user", "assistant", "user"]  # the question was stored, no AI answer


def test_claimed_conversation_keeps_ai_silent_and_customer_sees_human_reply(client, session_id, website_conv, admin_headers):
    assert client.post(api(f"/{website_conv}/claim"), headers=admin_headers).json()["status"] == "human"
    assert chat(client, session_id, "Hi?", website_conv).json()["reply"] is None
    sent = client.post(api(f"/{website_conv}/messages"), headers=admin_headers,
                       json={"message": "Hello, this is the showroom team.", "client_message_id": "cmid-0001-aaaa"})
    assert sent.status_code == 201 and sent.json()["metadata"]["delivery"] == "delivered"
    customer = client.get(f"/api/conversations/{website_conv}", params={"session_id": session_id}).json()
    last = customer["messages"][-1]
    assert customer["status"] == "human" and last["sender"] == "human" and last["content"].startswith("Hello, this")
    assert "admin@example.com" not in str(customer)  # the customer never learns which admin wrote


def test_resume_ai_lets_the_agent_answer_again_and_resolve_closes(client, session_id, website_conv, admin_headers):
    client.post(api(f"/{website_conv}/claim"), headers=admin_headers)
    assert client.post(api(f"/{website_conv}/resume-ai"), headers=admin_headers).json()["status"] == "active"
    again = chat(client, session_id, "Any SUVs?", website_conv).json()
    assert again["reply"] is not None and again["status"] == "active"
    assert client.post(api(f"/{website_conv}/resolve"), headers=admin_headers, json={"note": "done"}).json()["status"] == "closed"
    # a customer who writes after a resolve reopens it for the AI
    reopened = chat(client, session_id, "One more thing", website_conv).json()
    assert reopened["reply"] is not None and reopened["status"] == "active"
    detail = client.get(api(f"/{website_conv}"), headers=admin_headers).json()
    assert [e["type"] for e in detail["events"]] == ["claimed", "ai_resumed", "resolved", "reopened_by_customer"]


def test_admin_claiming_during_an_ai_reply_discards_the_ai_reply(app, client, session_id, db, admin_headers):
    class ClaimsWhileThinking:
        name = "race"

        def generate(self, system_prompt, history, tools=None):
            with get_session_factory()() as other:  # the admin acts from another request
                row = other.query(AdminUser).first()
                claim(other, convo["id"], AdminPrincipal(row.user_id, row.email, "t", "owner"))
            return LLMResponse(text="This AI answer must never be sent.")

    convo = {}
    first = chat(client, session_id, "Hello").json()
    convo["id"] = uuid.UUID(first["conversation_id"])
    app.dependency_overrides[get_llm_client] = lambda: ClaimsWhileThinking()
    admin_headers  # ensure an admin row exists
    res = chat(client, session_id, "Tell me about cars", first["conversation_id"]).json()
    assert res["reply"] is None and res["status"] == "human"
    db.expire_all()
    contents = [m.content for m in db.query(Message).filter(Message.conversation_id == convo["id"])]
    assert "This AI answer must never be sent." not in contents


# ---------- ownership and roles --------------------------------------------------------------------

def test_second_admin_cannot_take_a_claimed_conversation_without_takeover(client, website_conv, admin_headers, db):
    client.post(api(f"/{website_conv}/claim"), headers=admin_headers)
    agent = new_admin(db, "agent")
    assert client.post(api(f"/{website_conv}/claim"), headers=agent).status_code == 409
    assert client.post(api(f"/{website_conv}/claim"), headers=agent, json={"takeover": True}).status_code == 409  # agents may not
    assert client.post(api(f"/{website_conv}/messages"), headers=agent,
                       json={"message": "hi", "client_message_id": "cmid-0002-bbbb"}).status_code == 409
    assert client.post(api(f"/{website_conv}/resolve"), headers=agent).status_code == 403
    other_admin = new_admin(db, "admin")
    taken = client.post(api(f"/{website_conv}/claim"), headers=other_admin, json={"takeover": True})
    assert taken.status_code == 200 and taken.json()["assigned_email"].startswith("admin-")


def test_assign_release_and_team_list(client, website_conv, admin_headers, db):
    agent_headers = new_admin(db, "agent", "agent@example.com")
    team = client.get("/api/admin/team", headers=admin_headers).json()
    agent_id = next(m["user_id"] for m in team if m["email"] == "agent@example.com")
    assigned = client.post(api(f"/{website_conv}/assign"), headers=admin_headers, json={"admin_id": agent_id}).json()
    assert assigned["status"] == "human" and assigned["assigned_email"] == "agent@example.com"
    # the agent holds it, so they can release it back to the queue
    released = client.post(api(f"/{website_conv}/release"), headers=agent_headers).json()
    assert released["status"] == "handover" and released["assigned_to"] is None
    missing = client.post(api(f"/{website_conv}/assign"), headers=admin_headers, json={"admin_id": str(uuid.uuid4())})
    assert missing.status_code == 404


def test_roles_limit_inventory_and_documents_but_not_conversations(client, db, make_vehicle):
    agent = new_admin(db, "agent")
    assert client.get("/api/admin/vehicles", headers=agent).status_code == 200
    assert client.get(api(), headers=agent).status_code == 200
    body = {"make": "X", "model": "Y", "model_year": 2020, "price": "1", "currency": "PKR", "transmission": "manual",
            "fuel_type": "petrol", "condition": "used", "availability": "available"}
    assert client.post("/api/admin/vehicles", headers=agent, json=body).status_code == 403
    assert client.post("/api/admin/documents", headers=agent, files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")}).status_code == 403
    manager = new_admin(db, "admin")
    assert client.post("/api/admin/vehicles", headers=manager, json=body).status_code == 201
    assert client.get("/api/admin/me", headers=agent).json()["role"] == "agent"


# ---------- replies ---------------------------------------------------------------------------------

def test_reply_is_idempotent_and_validated(client, website_conv, admin_headers, db):
    body = {"message": "One answer", "client_message_id": "cmid-0003-cccc"}
    first = client.post(api(f"/{website_conv}/messages"), headers=admin_headers, json=body)
    again = client.post(api(f"/{website_conv}/messages"), headers=admin_headers, json=body)
    assert first.status_code == 201 and again.json()["id"] == first.json()["id"]
    assert db.query(Message).filter(Message.content == "One answer").count() == 1
    assert client.post(api(f"/{website_conv}/messages"), headers=admin_headers,
                       json={"message": "   ", "client_message_id": "cmid-0004-dddd"}).status_code in (400, 422)
    assert client.post(api(f"/{website_conv}/messages"), json=body).status_code == 401


def test_whatsapp_human_reply_goes_to_the_customer_and_ai_stays_silent(client, wa_env, sender, db, admin_headers):  # noqa: F811
    post(client, payload("I want to talk to someone", wamid="wamid.in.h1"))
    conv = db.query(Conversation).one()
    sender.sent.clear()
    request_handover(db, conv.id, "Customer asked")
    post(client, payload("hello?", wamid="wamid.in.h2"))
    assert sender.sent == []  # AI silent while the conversation waits for a person
    sent = client.post(api(f"/{conv.id}/messages"), headers=admin_headers,
                       json={"message": "Hi, *this* is Ali from the showroom.", "client_message_id": "cmid-0005-eeee"})
    assert sent.status_code == 201 and sent.json()["metadata"]["delivery"] == "sent"
    assert sender.sent[-1][0] == "text" and sender.sent[-1][1] == WA_ID
    assert sender.sent[-1][2] == "Hi, *this* is Ali from the showroom."  # not rewritten to the AI's formatting
    post(client, payload("thanks", wamid="wamid.in.h3"))
    assert len(sender.sent) == 1  # still only the human message
    detail = client.get(api(f"/{conv.id}"), headers=admin_headers).json()
    assert detail["status"] == "human" and detail["messages"][-1]["role"] == "user"
    human = [m for m in detail["messages"] if m["metadata"].get("sender") == "human"][0]
    assert human["metadata"]["whatsapp_delivery"] == "accepted"
    inbound = db.query(WhatsAppMessage).filter(WhatsAppMessage.direction == "inbound").all()
    assert {r.status for r in inbound} == {"processed"}


def test_whatsapp_reply_failure_is_recorded_and_can_be_retried(client, wa_env, app, db, admin_headers):  # noqa: F811
    fake = FakeSender(fail=True)
    app.dependency_overrides[get_whatsapp_sender] = lambda: fake
    post(client, payload("hi", wamid="wamid.in.f1"))
    conv = db.query(Conversation).one()
    res = client.post(api(f"/{conv.id}/messages"), headers=admin_headers,
                      json={"message": "Reply that fails", "client_message_id": "cmid-0006-ffff"})
    meta = res.json()["metadata"]
    assert res.status_code == 201 and meta["delivery"] == "failed" and "131030" in meta["delivery_error"]
    assert meta["whatsapp_delivery"] == "failed" and "131030" in meta["whatsapp_error"]
    # the message and its failure stay in the history; fixing the problem and retrying delivers it
    fake.fail = False
    retried = client.post(api(f"/{conv.id}/messages/{res.json()['id']}/retry"), headers=admin_headers).json()
    assert retried["metadata"]["delivery"] == "sent" and retried["metadata"]["whatsapp_delivery"] == "accepted"
    assert [s[2] for s in fake.sent] == ["Reply that fails"]
    assert client.post(api(f"/{conv.id}/messages/{res.json()['id']}/retry"), headers=admin_headers).status_code == 400


def test_inbox_lists_both_channels_with_filters_and_awaiting_flag(client, wa_env, sender, session_id, db, admin_headers):  # noqa: F811
    web = chat(client, session_id, "Hello").json()["conversation_id"]
    post(client, payload("hi from whatsapp", wamid="wamid.in.l1"))
    wa = db.query(Conversation).filter(Conversation.channel == "whatsapp").one()
    request_handover(db, wa.id, "needs a person")
    post(client, payload("anyone?", wamid="wamid.in.l2"))
    rows = client.get(api(), headers=admin_headers).json()
    assert [r["channel"] for r in rows] == ["whatsapp", "website"]  # the queue comes first
    assert rows[0]["awaiting_reply"] is True and rows[1]["awaiting_reply"] is False
    assert {r["id"] for r in rows} == {str(wa.id), web}
    assert [r["id"] for r in client.get(api(), params={"channel": "website"}, headers=admin_headers).json()] == [web]
    assert [r["id"] for r in client.get(api(), params={"q": WA_ID[-6:]}, headers=admin_headers).json()] == [str(wa.id)]
    assert client.get(api(), params={"assigned": "unassigned", "status": "handover"}, headers=admin_headers).json()[0]["id"] == str(wa.id)
    assert client.get(api(), params={"assigned": "me"}, headers=admin_headers).json() == []


def test_overview_reports_a_seven_day_series_by_channel(client, admin_headers, session_id):
    chat(client, session_id, "Hello")
    data = client.get("/api/admin/overview", headers=admin_headers).json()
    days = data["daily"]
    assert len(days) == 7 and days[0]["date"] < days[-1]["date"]
    assert days[-1]["website"] >= 1 and days[-1]["whatsapp"] == 0
