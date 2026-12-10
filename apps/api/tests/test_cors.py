"""CORS regression tests for the production setup (Vercel website -> Render API)."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app

VERCEL = "https://web-psi-brown-20.vercel.app"


@pytest.fixture
def prod_like_client(monkeypatch):
    # Value exactly as a person might paste it into Render: spaces and a trailing slash.
    monkeypatch.setenv("CORS_ORIGINS", f" http://localhost:3000 , {VERCEL}/ ")
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as client:
            yield client
    finally:
        get_settings.cache_clear()


def preflight(client, origin):
    return client.options(
        "/api/chat",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )


def test_preflight_allows_vercel_origin(prod_like_client):
    res = preflight(prod_like_client, VERCEL)
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == VERCEL
    assert "POST" in res.headers["access-control-allow-methods"]
    assert "content-type" in res.headers["access-control-allow-headers"].lower()


def test_chat_response_carries_cors_header_for_vercel(prod_like_client):
    res = prod_like_client.post(
        "/api/chat",
        json={"message": "hi", "session_id": "corstest0000000001"},
        headers={"Origin": VERCEL},
    )
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == VERCEL


@pytest.mark.parametrize(
    "origin",
    ["https://evil.example", "https://other-app.vercel.app", "http://web-psi-brown-20.vercel.app", VERCEL + ".evil.com"],
)
def test_preflight_rejects_other_origins(prod_like_client, origin):
    res = preflight(prod_like_client, origin)
    assert res.status_code == 400
    assert "access-control-allow-origin" not in res.headers


def test_no_wildcard_allowed_in_production():
    with pytest.raises(ValueError):
        Settings(app_env="production", cors_origins="*", database_url="sqlite://")


def test_origin_list_is_normalised():
    s = Settings(cors_origins=f"http://localhost:3000/, {VERCEL}/ ,")
    assert s.cors_origin_list == ["http://localhost:3000", VERCEL]
