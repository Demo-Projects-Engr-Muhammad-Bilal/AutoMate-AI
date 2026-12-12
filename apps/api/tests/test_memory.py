"""Customer memory across chats, and the website's "Delete chat"."""

import uuid

from app.models import Conversation, CustomerMemory, Message
from app.services.llm import LLMResponse, ToolCall, get_llm_client
from app.services.memory import get_notes, save_notes
from tests.test_whatsapp import WA_ID, payload, post, sender, wa_env  # noqa: F401  (fixtures)


class MemoryLLM:
    """Saves a note when asked to; records the instructions it was given each time."""

    name = "scripted"

    def __init__(self):
        self.prompts: list[str] = []

    def generate(self, system_prompt, history, tools=None):
        self.prompts.append(system_prompt)
        last = history[-1]
        if getattr(last, "role", "") == "user" and last.content.startswith("remember:"):
            return LLMResponse(text="", tool_calls=[ToolCall("1", "save_customer_notes", {"notes": last.content[9:]})])
        return LLMResponse(text="Sure.")


def use(app) -> MemoryLLM:
    llm = MemoryLLM()
    app.dependency_overrides[get_llm_client] = lambda: llm
    return llm


def chat(client, message, session, conversation=None):
    body = {"message": message, "session_id": session}
    if conversation:
        body["conversation_id"] = conversation
    return client.post("/api/chat", json=body)


def test_notes_follow_the_customer_into_a_new_chat_and_no_one_else(app, client, session_id):
    llm = use(app)
    assert chat(client, "remember: likes hybrids", session_id).status_code == 200
    llm.prompts.clear()
    chat(client, "hello again", session_id)  # a new conversation from the same browser
    assert "likes hybrids" in llm.prompts[-1]
    chat(client, "hello", uuid.uuid4().hex)
    assert "likes hybrids" not in llm.prompts[-1]


def test_notes_are_replaced_and_never_hold_long_numbers(db):
    save_notes(db, "website", "a" * 32, "budget 5000000, CNIC 35202-1234567-1, phone 0300 1234567")
    notes = get_notes(db, "website", "a" * 32)
    assert "5000000" in notes and "1234567" not in notes.replace("5000000", "")
    save_notes(db, "website", "a" * 32, "x" * 5000)
    assert len(get_notes(db, "website", "a" * 32)) == 1000
    save_notes(db, "website", "a" * 32, "  ")
    assert db.query(CustomerMemory).count() == 0


def test_whatsapp_remembers_the_number_after_a_chat_is_resolved(app, client, wa_env, sender, db):  # noqa: F811
    llm = use(app)
    post(client, payload(text="remember: wants an SUV"))
    db.query(Conversation).filter(Conversation.customer_ref == WA_ID).one().status = "closed"
    db.commit()
    llm.prompts.clear()
    post(client, payload(text="hi"))
    assert "wants an SUV" in llm.prompts[-1]


def test_deleting_the_chat_forgets_everything_but_keeps_the_record(app, client, db, session_id, admin_headers):
    llm = use(app)
    conversation = chat(client, "remember: likes hybrids", session_id).json()["conversation_id"]
    other = uuid.uuid4().hex
    chat(client, "remember: likes sedans", other)

    assert client.delete("/api/chat", params={"session_id": session_id}).status_code == 204
    assert client.delete("/api/chat", params={"session_id": session_id}).status_code == 204

    assert client.get(f"/api/conversations/{conversation}", params={"session_id": session_id}).status_code == 404
    assert chat(client, "hi", session_id, conversation).status_code == 404
    chat(client, "hello", session_id)
    assert "likes hybrids" not in llm.prompts[-1]
    assert get_notes(db, "website", other) == "likes sedans"
    # staff still have it, marked, and cannot send replies nobody would see
    detail = client.get(f"/api/admin/conversations/{conversation}", headers=admin_headers).json()
    assert detail["status"] == "closed" and any(e["type"] == "deleted_by_customer" for e in detail["events"])
    assert db.query(Message).filter(Message.conversation_id == uuid.UUID(conversation)).count() == 2
    reply = client.post(f"/api/admin/conversations/{conversation}/messages", headers=admin_headers,
                        json={"message": "hello?", "client_message_id": uuid.uuid4().hex})
    assert reply.status_code == 400


def test_delete_chat_needs_a_valid_session_id(client):
    assert client.delete("/api/chat").status_code == 422
    assert client.delete("/api/chat", params={"session_id": "short"}).status_code == 422
