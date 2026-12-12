"""Test configuration.

Default: SQLite + mock LLM + mock embeddings, so the suite runs offline.
Set TEST_DATABASE_URL to a PostgreSQL URL (with migrations applied) to run the same
tests against PostgreSQL.

Admin auth is tested with real JWT verification: a local ES256 key pair signs test
tokens and replaces Supabase's JWKS. Supabase Storage is replaced by an in-memory fake.
"""

import os
import time
import uuid

import pytest

os.environ["APP_ENV"] = "test"
os.environ["RATE_LIMIT_ENABLED"] = "false"  # test_rate_limit.py turns it on
os.environ["LLM_PROVIDER"] = "mock"
os.environ["EMBEDDING_PROVIDER"] = "mock"
os.environ["RAG_MIN_SIMILARITY"] = "0.2"
os.environ["SUPABASE_URL"] = "https://test-project.supabase.co"
os.environ["SUPABASE_PUBLISHABLE_KEY"] = "sb_publishable_test"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test_automate.db")

import jwt  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database.session import Base, get_engine, get_session_factory  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import AdminUser  # noqa: E402
from app.services.auth import TokenVerifier, get_token_verifier  # noqa: E402
from app.services.storage import get_storage  # noqa: E402

ISSUER = "https://test-project.supabase.co/auth/v1"
_PRIVATE_KEY = ec.generate_private_key(ec.SECP256R1())


class LocalVerifier(TokenVerifier):
    def __init__(self):
        self.issuer = ISSUER

    def _signing_key(self, token):
        return _PRIVATE_KEY.public_key()


def make_token(user_id: uuid.UUID, *, expires_in: int = 3600, audience: str = "authenticated",
               issuer: str = ISSUER, key=None) -> str:
    now = int(time.time())
    claims = {"sub": str(user_id), "aud": audience, "iss": issuer, "iat": now, "exp": now + expires_in,
              "role": "authenticated", "email": "admin@example.com"}
    return jwt.encode(claims, key or _PRIVATE_KEY, algorithm="ES256")


class FakeStorage:
    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.tokens: list[str] = []

    def upload(self, path, data, content_type, access_token):
        assert content_type == "application/pdf"
        self.tokens.append(access_token)
        self.objects[path] = data

    def download(self, path, access_token):
        return self.objects[path]

    def delete(self, path, access_token):
        self.objects.pop(path, None)


@pytest.fixture(autouse=True)
def clean_database():
    engine = get_engine()
    if engine.dialect.name == "sqlite":
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    else:
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "truncate table public.customer_memories, public.rate_limits, public.conversation_events, public.whatsapp_messages, public.document_chunks, public.knowledge_documents, public.test_drive_requests, "
                "public.vehicles, public.messages, public.conversations, public.admin_users cascade"
            )
    yield


@pytest.fixture
def storage() -> FakeStorage:
    return FakeStorage()


@pytest.fixture
def app(storage):
    application = create_app()
    application.dependency_overrides[get_token_verifier] = LocalVerifier
    application.dependency_overrides[get_storage] = lambda: storage
    return application


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db():
    session = get_session_factory()()
    yield session
    session.close()


@pytest.fixture
def admin_id(db) -> uuid.UUID:
    user_id = uuid.uuid4()
    db.add(AdminUser(user_id=user_id, email="admin@example.com", role="owner"))
    db.commit()
    return user_id


@pytest.fixture
def admin_headers(admin_id) -> dict:
    return {"Authorization": f"Bearer {make_token(admin_id)}"}


@pytest.fixture
def session_id() -> str:
    return "test-" + uuid.uuid4().hex


VEHICLE = {
    "make": "Toyota", "model": "Corolla", "variant": "Altis 1.6", "model_year": 2022, "price": "5250000",
    "currency": "PKR", "transmission": "automatic", "fuel_type": "petrol", "body_type": "Sedan",
    "mileage_km": 30000, "condition": "used", "color": "White", "description": "Single owner test record.",
    "specifications": {"engine": "1.6L", "seats": 5}, "availability": "available",
}


@pytest.fixture
def make_vehicle(client, admin_headers):
    def _make(**overrides):
        res = client.post("/api/admin/vehicles", json={**VEHICLE, **overrides}, headers=admin_headers)
        assert res.status_code == 201, res.text
        return res.json()

    return _make
