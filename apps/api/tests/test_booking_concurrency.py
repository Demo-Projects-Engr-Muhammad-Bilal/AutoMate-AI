"""Simultaneous confirmations. Needs real row and advisory locks, so PostgreSQL only:
set TEST_DATABASE_URL to run it."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from app.database.session import get_engine, get_session_factory
from app.models import Conversation, Message, TestDriveRequest
from app.services import bookings
from app.services.test_drives import create_test_drive_request

pytestmark = pytest.mark.skipif(get_engine().dialect.name != "postgresql", reason="needs PostgreSQL row locks")
PARALLEL = 8


def _conversation(db, ref: str) -> Conversation:
    conversation = Conversation(channel="website", customer_ref=ref)
    db.add(conversation)
    db.commit()
    return conversation


def _run_together(job):
    def attempt(i):
        with get_session_factory()() as session:
            try:
                return job(session, i)
            except Exception as exc:  # collected and asserted by the caller
                session.rollback()
                return exc

    with ThreadPoolExecutor(PARALLEL) as pool:
        return list(pool.map(attempt, range(PARALLEL)))


@pytest.mark.parametrize("round_", range(5))
def test_parallel_yes_messages_save_one_request(db, make_vehicle, round_):
    car = make_vehicle()
    conversation = _conversation(db, "s" * 20)
    day = (datetime.now(timezone.utc) + timedelta(days=3)).date().isoformat()
    db.add(Message(conversation_id=conversation.id, role="user", content="I'm Ali Khan, 03001234567", meta={}))
    db.commit()
    _, draft = bookings.prepare(db, conversation.id, {
        "vehicle_id": car["id"], "customer_name": "Ali Khan", "contact_number": "03001234567",
        "preferred_date": day, "preferred_time": "15:00"})
    db.add(Message(conversation_id=conversation.id, role="assistant", content="summary",
                   meta={"booking_draft": draft}))
    db.commit()
    db.add(Message(conversation_id=conversation.id, role="user", content="yes", meta={}))
    db.commit()
    conversation_id = conversation.id

    results = _run_together(lambda session, i: bookings.confirm(session, conversation_id, "website"))

    assert all(isinstance(r, dict) for r in results), results
    assert len({r["reference"] for r in results}) == 1
    assert db.query(TestDriveRequest).count() == 1


@pytest.mark.parametrize("round_", range(5))
def test_parallel_identical_requests_from_different_chats_save_one(db, make_vehicle, round_):
    car = make_vehicle()
    chats = [_conversation(db, "same-customer-session-01").id for _ in range(PARALLEL)]
    day = (datetime.now(timezone.utc) + timedelta(days=3)).date().isoformat()

    def book(session, i):
        request, created = create_test_drive_request(
            session, vehicle_id=car["id"], customer_name="Ali Khan", contact_number="03001234567",
            preferred_date=day, preferred_time="15:00", channel="website", conversation_id=chats[i])
        return (request.id, created)

    results = _run_together(book)

    assert all(isinstance(r, tuple) for r in results), results
    assert len({r[0] for r in results}) == 1 and sum(r[1] for r in results) == 1
    assert db.query(TestDriveRequest).count() == 1
