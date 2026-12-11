import uuid

from app.core.errors import AIRateLimitedError
from app.main import create_app
from app.services.llm import get_llm_client


def test_health_reports_database_ok(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["llm_provider"] == "mock"


def test_chat_creates_conversation_and_returns_reply(client, session_id):
    res = client.post("/api/chat", json={"message": "Hello there", "session_id": session_id})
    assert res.status_code == 200
    body = res.json()
    uuid.UUID(body["conversation_id"])
    assert body["reply"]["role"] == "assistant"
    assert "Hello there" in body["reply"]["content"]


def test_chat_continues_conversation_and_persists_history(client, session_id):
    first = client.post("/api/chat", json={"message": "First", "session_id": session_id}).json()
    conv_id = first["conversation_id"]
    second = client.post(
        "/api/chat", json={"message": "Second", "session_id": session_id, "conversation_id": conv_id}
    ).json()
    assert second["conversation_id"] == conv_id
    # The mock reports how many user turns the agent saw, proving history is loaded from the DB.
    assert "message 2" in second["reply"]["content"]

    history = client.get(f"/api/conversations/{conv_id}", params={"session_id": session_id})
    assert history.status_code == 200
    messages = history.json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant"]
    assert [messages[0]["content"], messages[2]["content"]] == ["First", "Second"]


def test_conversation_is_private_to_its_session(client, session_id):
    conv_id = client.post("/api/chat", json={"message": "Hi", "session_id": session_id}).json()["conversation_id"]
    other = "other-" + uuid.uuid4().hex
    assert client.get(f"/api/conversations/{conv_id}", params={"session_id": other}).status_code == 404
    res = client.post("/api/chat", json={"message": "Hi", "session_id": other, "conversation_id": conv_id})
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_unknown_conversation_returns_404(client, session_id):
    res = client.post(
        "/api/chat", json={"message": "Hi", "session_id": session_id, "conversation_id": str(uuid.uuid4())}
    )
    assert res.status_code == 404


def test_validation_rejects_blank_and_oversized_messages(client, session_id):
    blank = client.post("/api/chat", json={"message": "   ", "session_id": session_id})
    assert blank.status_code == 422
    assert blank.json()["error"]["code"] == "validation_error"
    huge = client.post("/api/chat", json={"message": "x" * 2001, "session_id": session_id})
    assert huge.status_code == 422
    missing_session = client.post("/api/chat", json={"message": "Hi"})
    assert missing_session.status_code == 422


def test_ai_failure_keeps_user_message_and_returns_friendly_error(session_id):
    from fastapi.testclient import TestClient

    class FailingLLM:
        name = "failing"

        def generate(self, system_prompt, history, tools=None):
            raise AIRateLimitedError()

    app = create_app()
    app.dependency_overrides[get_llm_client] = lambda: FailingLLM()
    with TestClient(app) as client:
        res = client.post("/api/chat", json={"message": "Are you there?", "session_id": session_id})
        assert res.status_code == 429
        error = res.json()["error"]
        assert error["code"] == "ai_rate_limited"
        assert "Traceback" not in error["message"]
        conv_id = error["conversation_id"]

        messages = client.get(f"/api/conversations/{conv_id}", params={"session_id": session_id}).json()["messages"]
        assert [m["role"] for m in messages] == ["user"]  # no fabricated assistant reply stored


def test_cors_allows_configured_frontend_origin(client):
    res = client.options(
        "/api/chat",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"},
    )
    assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"
    bad = client.options(
        "/api/chat", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in bad.headers
