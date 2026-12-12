"""Agent tool loop, human handover and admin conversation review."""

from app.agents.graph import build_system_prompt, run_agent
from app.models import Conversation
from app.services.llm import ChatTurn, LLMResponse, ToolCall, ToolResult
from app.services.llm import get_llm_client
from app.tools import ToolContext


class ScriptedLLM:
    """Returns the scripted responses in order and records what it was shown."""

    name = "scripted"

    def __init__(self, *responses):
        self.responses = list(responses)
        self.seen = []

    def generate(self, system_prompt, history, tools=None):
        self.seen.append((system_prompt, list(history), [t.name for t in tools or []]))
        return self.responses.pop(0)


def test_tool_loop_feeds_results_back_to_the_model(db, make_vehicle):
    car = make_vehicle()
    llm = ScriptedLLM(
        LLMResponse(tool_calls=[ToolCall("c1", "search_cars", {"make": "Toyota"})]),
        LLMResponse(text="We have a 2022 Toyota Corolla for PKR 5,250,000."),
    )
    ctx = ToolContext(db=db, channel="website")
    reply = run_agent(llm, "website", [ChatTurn("user", "Any Toyota?")], ctx=ctx)
    assert reply.startswith("We have")
    _, second_history, tool_names = llm.seen[1]
    result = second_history[-1]
    assert isinstance(result, ToolResult) and result.result["vehicles"][0]["vehicle_id"] == car["id"]
    assert {"search_cars", "prepare_test_drive", "confirm_test_drive", "search_knowledge_base",
            "request_human_handover"} <= set(tool_names)
    assert ctx.actions == [{"tool": "search_cars", "ok": True}]


def test_tool_rounds_are_capped(db):
    looping = [LLMResponse(tool_calls=[ToolCall(f"c{i}", "search_cars", {})]) for i in range(3)]
    llm = ScriptedLLM(*looping, LLMResponse(text="final answer"))
    reply = run_agent(llm, "website", [ChatTurn("user", "cars?")], ctx=ToolContext(db=db, channel="website"),
                      max_rounds=3)
    assert reply == "final answer"
    assert llm.seen[-1][2] == []  # last call offered no tools


def test_system_prompt_has_today_and_grounding_rules():
    prompt = build_system_prompt("whatsapp", with_tools=True)
    assert "Current channel: whatsapp" in prompt and "Today is" in prompt
    lowered = " ".join(prompt.lower().split())
    assert "only the team confirms it" in lowered and "nothing is saved yet" in lowered and "do not suggest cars that the tools did not return" in lowered


def test_vehicle_ids_from_earlier_replies_are_given_back_to_the_model(client, session_id, make_vehicle, app):
    car = make_vehicle()
    llm = ScriptedLLM(
        LLMResponse(tool_calls=[ToolCall("c1", "search_cars", {})]),
        LLMResponse(text="We have one Corolla."),
        LLMResponse(text="Sure, what date suits you?"),
    )
    app.dependency_overrides[get_llm_client] = lambda: llm
    first = client.post("/api/chat", json={"message": "cars?", "session_id": session_id}).json()
    client.post("/api/chat", json={"message": "book it", "session_id": session_id,
                                   "conversation_id": first["conversation_id"]})
    history = llm.seen[-1][1]
    assert car["id"] in history[1].content and "[reference:" in history[1].content
    # ...but the customer never sees the reference note.
    conv = client.get(f"/api/conversations/{first['conversation_id']}", params={"session_id": session_id}).json()
    assert all("[reference:" not in m["content"] for m in conv["messages"])


def test_customer_asking_for_human_flags_conversation(client, session_id, admin_headers):
    res = client.post("/api/chat", json={"message": "I want to talk to a human please", "session_id": session_id})
    assert res.status_code == 200 and "request_human_handover" in res.json()["reply"]["content"]
    conv_id = res.json()["conversation_id"]

    queue = client.get("/api/admin/conversations", params={"status": "handover"}, headers=admin_headers).json()
    assert [c["id"] for c in queue] == [conv_id]
    assert "human" in queue[0]["handover_reason"] and queue[0]["message_count"] == 2
    assert client.get("/api/admin/overview", headers=admin_headers).json()["conversations"]["handover"] == 1

    detail = client.get(f"/api/admin/conversations/{conv_id}", headers=admin_headers).json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][1]["metadata"]["tools"] == [{"tool": "request_human_handover", "ok": True}]

    resolved = client.patch(f"/api/admin/conversations/{conv_id}", json={"status": "closed"}, headers=admin_headers)
    assert resolved.json()["status"] == "closed"
    assert client.get("/api/admin/conversations", params={"status": "handover"}, headers=admin_headers).json() == []


def test_handover_tool_without_conversation_fails_cleanly(db):
    from app.tools import run_tool

    res = run_tool(ToolContext(db=db, channel="website"), "request_human_handover", {"reason": "x"})
    assert res["ok"] is False


def test_admin_conversation_filters(client, admin_headers, session_id, db):
    db.add(Conversation(channel="whatsapp", customer_ref="923001234567"))
    db.commit()
    client.post("/api/chat", json={"message": "hello", "session_id": session_id})
    all_convs = client.get("/api/admin/conversations", headers=admin_headers).json()
    assert {c["channel"] for c in all_convs} == {"website", "whatsapp"}
    wa = client.get("/api/admin/conversations", params={"channel": "whatsapp"}, headers=admin_headers).json()
    assert len(wa) == 1 and wa[0]["message_count"] == 0
    assert client.get("/api/admin/conversations", params={"channel": "sms"}, headers=admin_headers).status_code == 422
