"""Test configuration.

Default: SQLite + mock LLM, so the suite runs offline.
Set TEST_DATABASE_URL to a PostgreSQL URL (with migrations applied) to run the same
tests against PostgreSQL.
"""

import os
import uuid

import pytest

os.environ["APP_ENV"] = "test"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test_automate.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.database.session import Base, get_engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import conversation  # noqa: E402,F401  (registers models)


@pytest.fixture(autouse=True)
def clean_database():
    engine = get_engine()
    if engine.dialect.name == "sqlite":
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    else:
        with engine.begin() as conn:
            conn.exec_driver_sql("truncate table public.messages, public.conversations cascade")
    yield


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def session_id() -> str:
    return "test-" + uuid.uuid4().hex
