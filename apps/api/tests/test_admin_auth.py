"""Admin authentication and authorization (backend-enforced)."""

import uuid

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app.services import auth as auth_svc
from tests.conftest import make_token

ADMIN_ROUTES = [
    ("get", "/api/admin/overview"),
    ("get", "/api/admin/vehicles"),
    ("post", "/api/admin/vehicles"),
    ("get", "/api/admin/test-drives"),
    ("get", "/api/admin/conversations"),
    ("get", "/api/admin/documents"),
    ("delete", f"/api/admin/documents/{uuid.uuid4()}"),
]


@pytest.mark.parametrize("method,path", ADMIN_ROUTES)
def test_admin_routes_require_a_token(client, method, path):
    res = getattr(client, method)(path)
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "unauthenticated"


def test_bad_tokens_are_rejected(client, admin_id):
    other_key = ec.generate_private_key(ec.SECP256R1())
    for token in (
        "not-a-jwt",
        make_token(admin_id, expires_in=-10),
        make_token(admin_id, audience="anon"),
        make_token(admin_id, issuer="https://evil.example/auth/v1"),
        make_token(admin_id, key=other_key),  # forged signature
    ):
        res = client.get("/api/admin/me", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 401, token


def test_signed_in_non_admin_is_forbidden(client):
    token = make_token(uuid.uuid4())  # valid Supabase user, not in admin_users
    res = client.get("/api/admin/overview", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403 and res.json()["error"]["code"] == "forbidden"


def test_admin_can_use_dashboard_api(client, admin_headers, make_vehicle):
    make_vehicle()
    me = client.get("/api/admin/me", headers=admin_headers).json()
    assert me["email"] == "admin@example.com"
    overview = client.get("/api/admin/overview", headers=admin_headers).json()
    assert overview["vehicles"]["active"] == 1 and overview["vehicles"]["available"] == 1


class _Resp:
    def __init__(self, status, body=None):
        self.status_code, self._body = status, body or {}

    def json(self):
        return self._body


def test_login_proxies_supabase_and_returns_tokens_only_to_admins(client, admin_id, monkeypatch):
    calls = []

    def fake_post(url, params=None, json=None, headers=None, timeout=None):
        calls.append((url, params, headers))
        if json.get("password") == "right":
            user = admin_id if json["email"] == "admin@example.com" else uuid.uuid4()
            return _Resp(200, {"access_token": make_token(user), "refresh_token": "r1", "expires_at": 123})
        return _Resp(400, {"error": "invalid_grant"})

    monkeypatch.setattr(httpx, "post", fake_post)
    auth_svc.login_limiter.reset("ip:testclient", "email:admin@example.com", "email:user@example.com")

    ok = client.post("/api/admin/auth/login", json={"email": "Admin@Example.com", "password": "right"})
    assert ok.status_code == 200 and ok.json()["refresh_token"] == "r1"
    url, params, headers = calls[0]
    assert url.endswith("/auth/v1/token") and params == {"grant_type": "password"}
    assert headers["apikey"] == "sb_publishable_test"

    wrong = client.post("/api/admin/auth/login", json={"email": "admin@example.com", "password": "nope"})
    assert wrong.status_code == 401 and wrong.json()["error"]["message"] == "Invalid email or password."

    not_admin = client.post("/api/admin/auth/login", json={"email": "user@example.com", "password": "right"})
    assert not_admin.status_code == 403 and "access_token" not in not_admin.text


def test_login_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _Resp(400))
    auth_svc.login_limiter.reset("ip:testclient", "email:victim@example.com")
    codes = [client.post("/api/admin/auth/login", json={"email": "victim@example.com", "password": "x"}).status_code
             for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429
    auth_svc.login_limiter.reset("ip:testclient", "email:victim@example.com")


def test_admin_features_report_missing_configuration(monkeypatch):
    from app.core.config import Settings
    from app.core.errors import ServiceNotConfiguredError

    monkeypatch.setattr(auth_svc, "get_settings", lambda: Settings(supabase_url=None, supabase_publishable_key=None))
    with pytest.raises(ServiceNotConfiguredError):
        auth_svc.password_login("a@b.co", "x")
