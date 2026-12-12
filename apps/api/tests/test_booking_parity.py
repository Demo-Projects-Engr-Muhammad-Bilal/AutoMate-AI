"""The same booking, change and cancel journey on the website and on WhatsApp.

WhatsApp is driven through the signed webhook, including Meta re-delivering a message.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.models import Conversation, Message, TestDriveRequest
from app.services.llm import LLMResponse, ToolCall, get_llm_client
from tests.test_whatsapp import WA_ID, payload, post, sender, wa_env  # noqa: F401  (fixtures)

OTHER_WA_ID = "923009998877"


def day(n: int) -> str:
    return (datetime.now(ZoneInfo("Asia/Karachi")).date() + timedelta(days=n)).isoformat()


class Script:
    name = "scripted"

    def __init__(self):
        self.queue: list = []
        self.results: list[dict] = []

    def generate(self, system_prompt, history, tools=None):
        last = history[-1]
        if hasattr(last, "result"):
            self.results.append(last.result)
        return self.queue.pop(0)


class Channel:
    def __init__(self, name, client, script, wa_sender):
        self.name, self.client, self.script, self.sender = name, client, script, wa_sender
        self.counter = 0
        self.introduced = False
        self.conversations: dict[str, str] = {}

    def say(self, text, tool=None, args=None, *, who="ali", wamid=None) -> str:
        """Send one customer message and return the reply the customer received."""
        if who == "ali" and not self.introduced:
            self.introduced = True
            self.say("Hi, I'm Ali Khan, my number is 03001234567")
        if tool:
            self.script.queue.append(LLMResponse(tool_calls=[ToolCall("c1", tool, args or {})]))
        self.script.queue.append(LLMResponse(text="model text"))
        if self.name == "website":
            session = f"browser-{who}-0123456789"
            res = self.client.post("/api/chat", json={
                "message": text, "session_id": session, "conversation_id": self.conversations.get(who)})
            assert res.status_code == 200, res.text
            self.conversations[who] = res.json()["conversation_id"]
            return res.json()["reply"]["content"]
        self.counter += 1
        post(self.client, payload(text, wa_id=WA_ID if who == "ali" else OTHER_WA_ID,
                                  wamid=wamid or f"wamid.{self.counter}"))
        return self.sender.sent[-1][2]


@pytest.fixture(params=["website", "whatsapp"])
def channel(request, app, client, wa_env, sender):  # noqa: F811
    script = Script()
    app.dependency_overrides[get_llm_client] = lambda: script
    return Channel(request.param, client, script, sender)


def booking(car, **override):
    return {"vehicle_id": car["id"], "customer_name": "Ali Khan", "contact_number": "03001234567",
            "preferred_date": day(3), "preferred_time": "15:00", **override}


def all_requests(db):
    db.expire_all()
    return db.query(TestDriveRequest).all()


def test_book_change_and_cancel(channel, db, make_vehicle):
    car = make_vehicle()
    summary = channel.say("I want to test drive the Corolla", "prepare_test_drive", booking(car))
    assert "Nothing has been sent yet" in summary and all_requests(db) == []

    done = channel.say("yes", "confirm_test_drive")
    [saved] = all_requests(db)
    assert saved.reference in done and saved.channel == channel.name and saved.status == "new"

    change = channel.say("make it 5pm", "prepare_test_drive",
                         {"request_reference": saved.reference, "preferred_time": "17:00"})
    assert "Nothing has changed yet" in change and all_requests(db)[0].preferred_time.hour == 15
    channel.say("yes please", "confirm_test_drive")
    assert all_requests(db)[0].preferred_time.hour == 17 and len(all_requests(db)) == 1

    cancel = channel.say("cancel it", "prepare_test_drive_cancellation")
    assert "Nothing is cancelled yet" in cancel and all_requests(db)[0].status == "new"
    channel.say("yes cancel", "confirm_test_drive")
    assert all_requests(db)[0].status == "cancelled"

    # Both sides of the conversation are stored, in one conversation.
    conversation = db.query(Conversation).one()
    assert conversation.channel == channel.name
    assert db.query(Message).filter_by(conversation_id=conversation.id).count() == 14


def test_repeated_confirmations_keep_one_record(channel, db, make_vehicle):
    car = make_vehicle()
    channel.say("book it", "prepare_test_drive", booking(car))
    first = channel.say("yes", "confirm_test_drive")
    again = channel.say("yes", "confirm_test_drive")
    [saved] = all_requests(db)
    assert saved.reference in first and saved.reference in again and "already received" in again


def test_another_customer_cannot_change_or_cancel(channel, db, make_vehicle):
    car = make_vehicle()
    channel.say("book it", "prepare_test_drive", booking(car))
    channel.say("yes", "confirm_test_drive")
    [saved] = all_requests(db)
    for tool, args in [("prepare_test_drive_cancellation", {"request_reference": saved.reference}),
                       ("prepare_test_drive", {"request_reference": saved.reference, "preferred_time": "09:00"})]:
        channel.say(f"change {saved.reference}", tool, args, who="stranger")
        assert channel.script.results[-1]["ok"] is False
    channel.say("yes", "confirm_test_drive", who="stranger")
    assert all_requests(db)[0].status == "new" and all_requests(db)[0].preferred_time.hour == 15


def test_whatsapp_webhook_retry_does_not_book_twice(app, client, db, make_vehicle, wa_env, sender):  # noqa: F811
    script = Script()
    app.dependency_overrides[get_llm_client] = lambda: script
    channel = Channel("whatsapp", client, script, sender)
    car = make_vehicle()
    channel.say("book it", "prepare_test_drive", booking(car, contact_number=""))
    channel.say("yes", "confirm_test_drive", wamid="wamid.CONFIRM")
    sent = len(sender.sent)
    post(client, payload("yes", wamid="wamid.CONFIRM"))  # Meta delivers the same message again
    [saved] = all_requests(db)
    assert saved.contact_number == "+" + WA_ID and len(sender.sent) == sent and not script.queue
