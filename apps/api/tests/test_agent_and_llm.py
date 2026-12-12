import pytest

from app.agents.graph import build_agent, run_agent
from app.agents.prompts import SYSTEM_PROMPT
from app.core.config import Settings
from app.core.errors import AIRateLimitedError, AIServiceUnavailableError
from app.services.llm import ChatTurn, GeminiClient, LLMResponse


class RecordingLLM:
    name = "recording"

    def __init__(self):
        self.calls = []

    def generate(self, system_prompt, history, tools=None):
        self.calls.append((system_prompt, list(history)))
        return LLMResponse(text="ok")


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
    for phrase in ("never invent vehicle prices", "never say a test drive is booked"):
        assert phrase in lowered


def test_mock_provider_is_refused_in_production():
    with pytest.raises(ValueError):
        Settings(app_env="production", llm_provider="mock")


def test_supabase_url_gets_psycopg_driver():
    s = Settings(database_url="postgresql://u:p@db.example.supabase.co:5432/postgres")
    assert s.database_url.startswith("postgresql+psycopg://")


# --- Gemini client retry, fallback and error mapping (Google client faked; no network) ---

class _FakeResponse:
    def __init__(self, text):
        self.text = text


def _api_error(code):
    from google.genai import errors

    cls = errors.ClientError if code < 500 else errors.ServerError
    return cls(code, {"error": {"code": code, "message": "x", "status": "X"}})


def _gemini_with(behaviour, fallback_models=None, retries=2):
    """behaviour(model, call_no) returns a response or raises."""
    from google.genai import types

    client = GeminiClient.__new__(GeminiClient)
    client._types = types
    client._model = "primary"
    client._models = ["primary", *(fallback_models or [])]
    client._retries = retries
    client._backoff = 0
    client.calls = []

    class Models:
        def generate_content(self, **kwargs):
            client.last_kwargs = kwargs
            client.calls.append(kwargs["model"])
            return behaviour(kwargs["model"], len(client.calls))

    class FakeClient:
        models = Models()

    client._client = FakeClient()
    return client


def test_gemini_maps_roles_and_returns_text():
    client = _gemini_with(lambda m, n: _FakeResponse("  Hello!  "))
    out = client.generate("sys", [ChatTurn("user", "a"), ChatTurn("assistant", "b"), ChatTurn("user", "c")])
    assert out.text == "Hello!"
    roles = [c.role for c in client.last_kwargs["contents"]]
    assert roles == ["user", "model", "user"]
    assert client.last_kwargs["config"].system_instruction == "sys"


def test_gemini_retries_transient_503_on_same_model():
    def flaky(model, n):
        if n == 1:
            raise _api_error(503)
        return _FakeResponse("ok")

    client = _gemini_with(flaky)
    assert client.generate("sys", [ChatTurn("user", "hi")]).text == "ok"
    assert client.calls == ["primary", "primary"]


def test_gemini_falls_back_when_primary_is_overloaded():
    def overloaded(model, n):
        if model == "primary":
            raise _api_error(503)
        return _FakeResponse("from fallback")

    client = _gemini_with(overloaded, fallback_models=["backup"])
    assert client.generate("sys", [ChatTurn("user", "hi")]).text == "from fallback"
    assert client.calls == ["primary", "primary", "backup"]


def test_gemini_falls_back_on_rate_limit_without_retrying_same_model():
    def limited(model, n):
        if model == "primary":
            raise _api_error(429)
        return _FakeResponse("ok")

    client = _gemini_with(limited, fallback_models=["backup"])
    assert client.generate("sys", [ChatTurn("user", "hi")]).text == "ok"
    assert client.calls == ["primary", "backup"]


def test_gemini_rate_limit_on_every_model_maps_to_429_error():
    with pytest.raises(AIRateLimitedError):
        _gemini_with(lambda m, n: (_ for _ in ()).throw(_api_error(429)), fallback_models=["backup"]).generate(
            "sys", [ChatTurn("user", "hi")]
        )


def test_gemini_auth_errors_are_not_retried():
    client = _gemini_with(lambda m, n: (_ for _ in ()).throw(_api_error(403)), fallback_models=["backup"])
    with pytest.raises(AIServiceUnavailableError):
        client.generate("sys", [ChatTurn("user", "hi")])
    assert client.calls == ["primary"]


def test_gemini_server_network_and_empty_errors_map_to_unavailable():
    def server(m, n):
        raise _api_error(503)

    def network(m, n):
        raise TimeoutError("timed out")

    for behaviour in (server, network, lambda m, n: _FakeResponse("")):
        with pytest.raises(AIServiceUnavailableError):
            _gemini_with(behaviour, fallback_models=["backup"]).generate("sys", [ChatTurn("user", "hi")])


def test_fallback_models_setting_is_parsed():
    s = Settings(gemini_fallback_models=" a , b ,")
    assert s.gemini_fallback_model_list == ["a", "b"]


def test_remote_postgres_connections_are_encrypted():
    import ssl

    from sqlalchemy import make_url

    from app.database.session import _postgres_connect_args

    remote_pg8000 = make_url("postgresql+pg8000://u:p@aws-1-x.pooler.supabase.com:5432/postgres")
    ctx = _postgres_connect_args(remote_pg8000, None)["ssl_context"]
    assert isinstance(ctx, ssl.SSLContext)

    remote_psycopg = make_url("postgresql+psycopg://u:p@db.example.supabase.co:5432/postgres")
    assert _postgres_connect_args(remote_psycopg, None) == {"sslmode": "require"}
    assert _postgres_connect_args(remote_psycopg, "ca.crt") == {"sslmode": "verify-full", "sslrootcert": "ca.crt"}

    local = make_url("postgresql+pg8000://u:p@127.0.0.1:54329/automate")
    assert _postgres_connect_args(local, None) == {}


def test_database_diagnostics_give_hints_without_leaking_password():
    from app.database.session import describe_database_url, diagnose_database_error

    secret = "S3cretPassw0rd"
    pooler = f"postgresql+psycopg://postgres.abcd:{secret}@aws-1-eu-west-1.pooler.supabase.com:5432/postgres"
    direct = f"postgresql+psycopg://postgres:{secret}@db.abcd.supabase.co:5432/postgres"
    pg8000 = f"postgresql+pg8000://postgres.abcd:{secret}@aws-1-eu-west-1.pooler.supabase.com:5432/postgres"

    cases = [
        (ModuleNotFoundError("No module named 'pg8000'"), pg8000, "postgresql://"),
        (Exception('password authentication failed for user "postgres.abcd"'), pooler, "wrong database password"),
        (Exception("FATAL: Tenant or user not found"), pooler, "postgres.<project-ref>"),
        (Exception("connection failed: Network is unreachable"), direct, "Session pooler"),
        (Exception("boom"), "postgresql+psycopg://u@aws-1.pooler.supabase.com:5432/postgres", "no password"),
    ]
    for exc, url, expected in cases:
        text = diagnose_database_error(exc, url)
        assert expected in text, text
        assert secret not in text

    assert "host_type=supabase-pooler" in describe_database_url(pooler)
    assert "host_type=supabase-direct" in describe_database_url(direct)
    assert secret not in describe_database_url(pooler)
    assert describe_database_url("not a url") == "DATABASE_URL is not a valid database URL"


def test_database_diagnostics_include_sanitized_detail():
    from app.database.session import diagnose_database_error

    url = "postgresql+psycopg://postgres.abcd:S3cretPassw0rd@aws-0-x.pooler.supabase.com:5432/postgres"
    exc = Exception('connection failed: server said "S3cretPassw0rd" weird\nsecond line')
    text = diagnose_database_error(exc, url)
    assert "S3cretPassw0rd" not in text
    assert "detail: connection failed: server said \"***\" weird second line" in text
    assert "\n" not in text


def test_settings_strip_pasted_whitespace():
    s = Settings(
        database_url="postgresql://u:p@aws-0-x.pooler.supabase.com:5432/postgres \n",
        gemini_api_key="  key  ",
    )
    assert s.database_url.endswith("/postgres")
    assert s.gemini_api_key == "key"


def test_supabase_settings_accept_alternative_names_and_quotes(monkeypatch):
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.setenv("NEXT_PUBLIC_SUPABASE_URL", ' "https://abc.supabase.co/" ')
    monkeypatch.setenv("SUPABASE_ANON_KEY", "'sb_publishable_x'")
    s = Settings(_env_file=None)
    assert s.supabase_base_url == "https://abc.supabase.co"
    assert s.supabase_publishable_key == "sb_publishable_x"


def test_health_reports_admin_config_without_values(client):
    body = client.get("/health").json()
    auth = body["admin_auth"]
    assert (auth["supabase_url_set"], auth["supabase_url_valid"], auth["publishable_key_set"]) == (True, True, True)
    assert auth["env_seen"]["'SUPABASE_URL'"] == "set"
    assert "sb_publishable_test" not in str(body)
