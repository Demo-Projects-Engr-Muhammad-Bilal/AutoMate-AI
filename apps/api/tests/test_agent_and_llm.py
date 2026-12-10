import pytest

from app.agents.graph import build_agent, run_agent
from app.agents.prompts import SYSTEM_PROMPT
from app.core.config import Settings
from app.core.errors import AIRateLimitedError, AIServiceUnavailableError
from app.services.llm import ChatTurn, GeminiClient


class RecordingLLM:
    name = "recording"

    def __init__(self):
        self.calls = []

    def generate(self, system_prompt, history):
        self.calls.append((system_prompt, list(history)))
        return "ok"


def test_agent_graph_runs_prepare_then_respond():
    llm = RecordingLLM()
    reply = run_agent(llm, "website", [ChatTurn("user", "hi")])
    assert reply == "ok"
    prompt, history = llm.calls[0]
    assert prompt.startswith(SYSTEM_PROMPT)
    assert "Current channel: website" in prompt
    assert history == [ChatTurn("user", "hi")]


def test_agent_trims_history_and_starts_with_user_turn():
    llm = RecordingLLM()
    history = [ChatTurn("user" if i % 2 == 0 else "assistant", f"m{i}") for i in range(9)]  # ends with user
    run_agent(llm, "whatsapp", history, max_history=4)
    _, seen = llm.calls[0]
    assert seen[0].role == "user"
    assert seen[-1] == ChatTurn("user", "m8")
    assert len(seen) <= 4


def test_agent_refuses_history_without_trailing_user_message():
    with pytest.raises(ValueError):
        build_agent(RecordingLLM()).invoke({"channel": "website", "history": [ChatTurn("assistant", "hi")]})


def test_system_prompt_forbids_fabrication():
    lowered = SYSTEM_PROMPT.lower()
    for phrase in ("never invent vehicle prices", "never claim that a test drive"):
        assert phrase in lowered


def test_mock_provider_is_refused_in_production():
    with pytest.raises(ValueError):
        Settings(app_env="production", llm_provider="mock")


def test_supabase_url_gets_psycopg_driver():
    s = Settings(database_url="postgresql://u:p@db.example.supabase.co:5432/postgres")
    assert s.database_url.startswith("postgresql+psycopg://")


# --- Gemini client error mapping (the Google client is faked; no network) ---

class _FakeResponse:
    def __init__(self, text):
        self.text = text


def _gemini_with(behaviour):
    client = GeminiClient.__new__(GeminiClient)
    from google.genai import types

    client._types = types
    client._model = "test-model"

    class Models:
        def generate_content(self, **kwargs):
            client.last_kwargs = kwargs
            return behaviour()

    class FakeClient:
        models = Models()

    client._client = FakeClient()
    return client


def test_gemini_maps_roles_and_returns_text():
    client = _gemini_with(lambda: _FakeResponse("  Hello!  "))
    out = client.generate("sys", [ChatTurn("user", "a"), ChatTurn("assistant", "b"), ChatTurn("user", "c")])
    assert out == "Hello!"
    roles = [c.role for c in client.last_kwargs["contents"]]
    assert roles == ["user", "model", "user"]
    assert client.last_kwargs["config"].system_instruction == "sys"


def test_gemini_rate_limit_maps_to_429_error():
    from google.genai import errors

    def boom():
        raise errors.ClientError(429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})

    with pytest.raises(AIRateLimitedError):
        _gemini_with(boom).generate("sys", [ChatTurn("user", "hi")])


def test_gemini_server_and_network_errors_map_to_unavailable():
    from google.genai import errors

    def server():
        raise errors.ServerError(503, {"error": {"code": 503, "message": "down", "status": "UNAVAILABLE"}})

    def network():
        raise TimeoutError("timed out")

    for behaviour in (server, network, lambda: _FakeResponse("")):
        with pytest.raises(AIServiceUnavailableError):
            _gemini_with(behaviour).generate("sys", [ChatTurn("user", "hi")])
