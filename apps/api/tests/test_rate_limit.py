"""Abuse protection: rate limits, request size limits and history limits."""

import logging
import threading
import uuid

import pytest
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.models.conversation import Conversation, Message
from app.models.rate_limit import RateLimitCounter
from app.services import rate_limit
from app.services.conversation import _within_budget
from app.services.llm import ChatTurn
from tests.test_whatsapp import WA_ID, payload, post, sender, wa_env  # noqa: F401  (fixtures)

ALL = ("CHAT_IP", "CHAT_SESSION", "CHAT_REPEAT", "CHAT_NEW_IP", "AI_GLOBAL", "WHATSAPP", "PUBLIC_READ", "ADMIN_IP")


@pytest.fixture
def limits(monkeypatch):
    """Turn limiting on with every rule off; each test sets only the rules it is about."""

    def use(**rules):
        monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
        for name in ALL:
            monkeypatch.setenv(f"RATE_LIMIT_{name}", rules.get(name.lower(), ""))
        get_settings.cache_clear()
        rate_limit._memory.clear()

    yield use
    monkeypatch.undo()
    get_settings.cache_clear()


def chat(client, message="hello", session=None, conversation=None, **headers):
    body = {"message": message, "session_id": session or "s" * 32}
    if conversation:
        body["conversation_id"] = conversation
    return client.post("/api/chat", json=body, headers=headers)


def fresh():
    return uuid.uuid4().hex


def test_session_limit_answers_429_with_retry_after_and_stores_nothing_more(client, limits, db):
    limits(chat_session="2/3600")
    first = chat(client, "one")
    conversation = first.json()["conversation_id"]
    assert chat(client, "two", conversation=conversation).status_code == 200
    stored = db.query(Message).count()
    blocked = chat(client, "three", conversation=conversation)
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "rate_limited"
    assert 0 < int(blocked.headers["Retry-After"]) <= 3600
    assert db.query(Message).count() == stored


def test_new_session_ids_do_not_get_round_the_ip_limit(client, limits):
    limits(chat_ip="3/3600", chat_session="100/3600")
    codes = [chat(client, f"m{i}", session=fresh()).status_code for i in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_starting_many_conversations_is_limited_separately(client, limits):
    limits(chat_new_ip="2/3600")
    session = fresh()
    first = chat(client, "a", session=session)
    assert chat(client, "b", session=fresh()).status_code == 200
    assert chat(client, "c", session=fresh()).status_code == 429
    # an existing conversation can carry on
    assert chat(client, "d", session=session, conversation=first.json()["conversation_id"]).status_code == 200


def test_the_same_message_repeated_is_refused(client, limits):
    limits(chat_repeat="2/3600")
    assert [chat(client, "Price?").status_code, chat(client, " price? ").status_code] == [200, 200]
    assert chat(client, "PRICE?").status_code == 429
    assert chat(client, "something else").status_code == 200


def test_site_wide_budget_is_not_used_up_by_rejected_callers(client, limits):
    limits(chat_session="1/3600", ai_global="2/3600")
    spammer = fresh()
    assert chat(client, "a", session=spammer).status_code == 200
    for i in range(5):
        assert chat(client, f"spam {i}", session=spammer).status_code == 429
    assert chat(client, "b", session=fresh()).status_code == 200
    assert chat(client, "c", session=fresh()).status_code == 429


def test_the_address_set_by_the_proxy_is_used_not_the_forwarded_header(client, limits):
    limits(chat_ip="1/3600")
    real = {"CF-Connecting-IP": "203.0.113.7"}
    assert chat(client, "a", **real, **{"X-Forwarded-For": "1.1.1.1"}).status_code == 200
    assert chat(client, "b", session=fresh(), **real, **{"X-Forwarded-For": "2.2.2.2"}).status_code == 429
    assert chat(client, "c", session=fresh(), **{"CF-Connecting-IP": "203.0.113.8"}).status_code == 200


def test_counters_hold_no_addresses_or_session_ids_and_logs_no_personal_data(client, limits, db, caplog):
    limits(chat_ip="1/3600", chat_session="5/3600")
    session = fresh()
    headers = {"CF-Connecting-IP": "203.0.113.9"}
    chat(client, "my number is 03001234567", session=session, **headers)
    with caplog.at_level(logging.WARNING):
        assert chat(client, "again 03001234567", session=session, **headers).status_code == 429
    keys = db.scalars(select(RateLimitCounter.key)).all()
    assert keys and all(len(k) == 64 for k in keys)
    assert "Rate limited scope=chat-ip" in caplog.text
    for secret in ("203.0.113.9", session, "03001234567"):
        assert secret not in caplog.text


def test_limits_stay_on_when_the_counter_storage_fails(client, limits, monkeypatch, caplog):
    limits(chat_session="2/3600")

    def broken(*args):
        raise RuntimeError("database down")

    monkeypatch.setattr(rate_limit, "_increment", broken)
    assert [chat(client, f"m{i}").status_code for i in range(3)] == [200, 200, 429]
    assert "Rate limit storage failed (RuntimeError)" in caplog.text


def test_a_window_ends(limits):
    limits()
    rules = rate_limit.parse_rules("1/60")
    rate_limit.hit("t", "x", rules, now=1_000_000)
    with pytest.raises(rate_limit.Exceeded) as first:
        rate_limit.hit("t", "x", rules, now=1_000_001)
    assert first.value.first and first.value.retry_after == 19  # window began at 999960
    rate_limit.hit("t", "x", rules, now=1_000_020)


def test_concurrent_requests_cannot_exceed_the_limit(limits, db):
    if db.get_bind().dialect.name != "postgresql":
        pytest.skip("needs PostgreSQL")
    limits()
    rules = rate_limit.parse_rules("10/3600")
    results: list[bool] = []

    def one():
        try:
            rate_limit.hit("burst", "x", rules)
            results.append(True)
        except rate_limit.Exceeded:
            results.append(False)

    threads = [threading.Thread(target=one) for _ in range(40)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(results) == 40 and results.count(True) == 10


def test_public_reads_and_admin_routes_are_limited(client, limits, admin_headers):
    limits(public_read="2/3600", admin_ip="1/3600")
    assert [client.get("/api/vehicles").status_code for _ in range(3)] == [200, 200, 429]
    assert client.get("/api/admin/me", headers=admin_headers).status_code == 200
    assert client.get("/api/admin/conversations", headers=admin_headers).status_code == 429


def test_whatsapp_flood_gets_one_notice_and_no_more_ai_calls(client, wa_env, sender, db, limits):  # noqa: F811
    limits(whatsapp="2/3600")
    for i in range(5):
        assert post(client, payload(text=f"message {i}")).status_code == 200
    texts = [s[2] for s in sender.sent]
    assert len(texts) == 3 and "very quickly" in texts[-1]
    assert db.query(Message).filter(Message.role == "user").count() == 2


def test_whatsapp_messages_for_a_person_are_never_dropped(client, wa_env, sender, db, limits):  # noqa: F811
    limits(whatsapp="1/3600")
    post(client, payload(text="hello"))
    conversation = db.query(Conversation).filter(Conversation.customer_ref == WA_ID).one()
    conversation.status = "handover"
    db.commit()
    for i in range(3):
        post(client, payload(text=f"waiting {i}"))
    assert db.query(Message).filter(Message.role == "user").count() == 4


@pytest.mark.parametrize("path,size", [("/api/chat", 70_000), ("/api/admin/auth/login", 70_000),
                                       ("/api/admin/documents", 12 * 1024 * 1024),
                                       ("/api/admin/vehicles/images", 7 * 1024 * 1024)])
def test_oversized_bodies_are_refused_before_sign_in_or_parsing(client, path, size):
    res = client.post(path, content=b"x" * size, headers={"Content-Type": "application/json"})
    assert res.status_code == 413 and res.json()["error"]["code"] == "payload_too_large"


def test_oversized_body_without_a_length_is_cut_off(client):
    res = client.post("/api/chat", content=(b"x" * 10_000 for _ in range(10)),
                      headers={"Content-Type": "application/json"})
    assert res.status_code == 413


def test_old_history_is_dropped_when_it_grows_too_long():
    turns = [ChatTurn("user", "a" * 600), ChatTurn("assistant", "b" * 600), ChatTurn("user", "c" * 600)]
    assert [t.content[0] for t in _within_budget(turns, 1300)] == ["b", "c"]
    assert [t.content[0] for t in _within_budget(turns, 100)] == ["c"]


def test_bad_limit_settings_are_refused():
    with pytest.raises(ValueError):
        Settings(rate_limit_chat_ip="ten per minute")


def test_a_chat_message_costs_one_counter_write_however_many_rules_apply(client, limits, monkeypatch):
    limits(chat_ip="10/60,60/3600", chat_session="4/10,8/60", chat_repeat="3/60", chat_new_ip="10/3600",
           ai_global="100/86400")
    writes = []
    real = rate_limit._increment
    monkeypatch.setattr(rate_limit, "_increment", lambda *a: writes.append(a) or real(*a))
    assert chat(client).status_code == 200
    assert len(writes) == 1 and len(writes[0][0]) == 7
