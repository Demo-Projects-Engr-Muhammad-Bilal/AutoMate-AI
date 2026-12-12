"""Multi-turn booking conversations through the real chat endpoint.

The model is scripted, so these tests check what the backend guarantees whatever
the model does: nothing is saved before the customer's next message, what is saved
is what was summarised, and changes, cancellations and failures behave.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.core.errors import AIServiceUnavailableError
from app.models import Conversation, Message, TestDriveRequest
from app.services.llm import ChatTurn, LLMResponse, ToolCall, ToolResult, get_llm_client


def day(n: int = 3) -> str:
    return (datetime.now(ZoneInfo("Asia/Karachi")).date() + timedelta(days=n)).isoformat()


def call(name: str, **args) -> LLMResponse:
    return LLMResponse(tool_calls=[ToolCall(f"c-{name}", name, args)])


def say(text: str) -> LLMResponse:
    return LLMResponse(text=text)


class Script:
    name = "scripted"

    def __init__(self):
        self.queue: list = []
        self.results: list[dict] = []
        self.histories: list[list] = []

    def generate(self, system_prompt, history, tools=None):
        self.histories.append(list(history))
        if history and isinstance(history[-1], ToolResult):
            self.results.append(history[-1].result)
        item = self.queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def chat(app, client, session_id):
    script = Script()
    app.dependency_overrides[get_llm_client] = lambda: script
    state = {"conversation_id": None, "introduced": False}

    def send(text: str, *responses):
        if not state["introduced"]:
            state["introduced"] = True
            send("Hi, I'm Ali Khan, my number is 0300 1234567", say("Hello Ali, how can I help?"))
        script.queue.extend(responses)
        # The model always answers after a tool; where the backend writes the reply it is ignored.
        if responses and isinstance(responses[-1], LLMResponse) and responses[-1].tool_calls:
            script.queue.append(say("unused"))
        res = client.post("/api/chat", json={"message": text, "session_id": session_id,
                                             "conversation_id": state["conversation_id"]})
        if res.status_code == 200:
            state["conversation_id"] = res.json()["conversation_id"]
            assert not script.queue, "the agent did not use every scripted turn"
        return res

    send.script = script
    send.state = state
    return send


def details(car, **override):
    return {"vehicle_id": car["id"], "customer_name": "Ali Khan", "contact_number": "0300 1234567",
            "preferred_date": day(), "preferred_time": "15:00", **override}


def requests(db) -> list[TestDriveRequest]:
    db.expire_all()
    return db.query(TestDriveRequest).all()


def test_summary_first_then_the_customers_yes_saves_exactly_that(chat, db, make_vehicle):
    car = make_vehicle()
    chat("Can I test drive the Corolla?", call("prepare_test_drive", vehicle_id=car["id"]),
         say("Which day and time suit you?"))
    assert "Still needed" in chat.script.results[-1]["error"]

    chat("In three days at 3pm, I'm Ali Khan, 0300 1234567", call("prepare_test_drive", **details(car)),
         say("Here is the summary. Shall I send this request?"))
    assert chat.script.results[-1]["saved"] is False and requests(db) == []

    res = chat("Yes please", call("confirm_test_drive"), say("unused"))
    [saved] = requests(db)
    assert saved.status == "new" and saved.preferred_time.strftime("%H:%M") == "15:00"
    assert saved.contact_number == "03001234567" and saved.customer_name == "Ali Khan"
    # The customer always receives the reference, even if the model forgot it.
    assert saved.reference in res.json()["reply"]["content"]
    assert str(saved.conversation_id) == chat.state["conversation_id"]


def test_the_model_cannot_confirm_in_the_same_turn(chat, db, make_vehicle):
    car = make_vehicle()
    chat("Book the Corolla, Ali Khan 03001234567, in three days at 3pm",
         call("prepare_test_drive", **details(car)), call("confirm_test_drive"), say("Shall I send this request?"))
    assert chat.script.results[-1]["ok"] is False and requests(db) == []


def test_confirm_without_a_summary_saves_nothing(chat, db, make_vehicle):
    make_vehicle()
    chat("yes", call("confirm_test_drive"), say("Which car would you like to drive?"))
    assert chat.script.results[-1]["ok"] is False and requests(db) == []


def test_history_tells_the_model_what_is_waiting(chat, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))
    chat("what colour is it?", say("It is white."))
    earlier = [t.content for t in chat.script.histories[-1] if isinstance(t, ChatTurn) and t.role == "assistant"]
    assert "waiting for the customer's confirmation" in earlier[-1] and "preferred_time=15:00" in earlier[-1]


def test_changed_time_before_confirming_saves_only_the_new_one(chat, db, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))
    chat("make it 5pm", call("prepare_test_drive", **details(car, preferred_time="17:00")),
         say("Updated. Shall I send it?"))
    chat("yes", call("confirm_test_drive"), say("unused"))
    [saved] = requests(db)
    assert saved.preferred_time.strftime("%H:%M") == "17:00"


def test_repeating_the_summary_call_on_yes_still_confirms(chat, db, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))
    chat("yes", call("prepare_test_drive", **details(car)), call("confirm_test_drive"), say("unused"))
    assert len(requests(db)) == 1


def test_a_second_yes_does_not_book_twice(chat, db, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))
    chat("yes", call("confirm_test_drive"), say("unused"))
    chat("yes!", call("confirm_test_drive"), say("unused"))
    assert chat.script.results[-1]["request"]["already_submitted"] is True
    chat("book it again", call("prepare_test_drive", **details(car)), say("You already have this request."))
    assert chat.script.results[-1]["saved"] is True and len(requests(db)) == 1


def test_changing_a_saved_request_updates_it_after_confirmation(chat, db, client, admin_headers, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))
    chat("yes", call("confirm_test_drive"), say("unused"))
    [original] = requests(db)
    client.patch(f"/api/admin/test-drives/{original.id}", json={"status": "confirmed"}, headers=admin_headers)

    chat("can we do the day after instead?",
         call("prepare_test_drive", request_reference=original.reference, preferred_date=day(4)),
         say("Shall I change it?"))
    [unchanged] = requests(db)
    assert unchanged.preferred_date.isoformat() == day(3) and unchanged.status == "confirmed"

    chat("yes", call("confirm_test_drive"), say("unused"))
    [changed] = requests(db)
    assert changed.id == original.id and changed.preferred_date.isoformat() == day(4)
    assert changed.status == "new" and "Changed by the customer" in changed.admin_notes


def test_cancelling_needs_confirmation_too(chat, db, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))
    chat("yes", call("confirm_test_drive"), say("unused"))
    chat("cancel it", call("prepare_test_drive_cancellation"), say("Shall I cancel it?"))
    assert requests(db)[0].status == "new"
    chat("yes cancel", call("confirm_test_drive"), say("unused"))
    assert requests(db)[0].status == "cancelled"
    chat("what did I book?", call("get_test_drive_requests"), say("Only a cancelled request."))
    assert chat.script.results[-1]["requests"][0]["status"] == "cancelled"


def test_another_customer_cannot_see_or_change_a_request(chat, app, client, db, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))
    chat("yes", call("confirm_test_drive"), say("unused"))
    [saved] = requests(db)
    chat.script.queue.extend([call("prepare_test_drive_cancellation", request_reference=saved.reference),
                              say("I can't find that request.")])
    client.post("/api/chat", json={"message": f"cancel {saved.reference}", "session_id": "someone-else-123456789"})
    assert chat.script.results[-1]["ok"] is False and requests(db)[0].status == "new"


@pytest.mark.parametrize("override,fragment", [
    ({"preferred_date": "2020-01-01"}, "past"),
    ({"preferred_date": day(200)}, "within the next 90 days"),
    ({"contact_number": "12345"}, "contact number"),
    ({"preferred_time": "evening"}, "time"),
])
def test_bad_values_are_reported_and_not_saved(chat, db, make_vehicle, override, fragment):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car, **override)), say("That will not work."))
    assert fragment in chat.script.results[-1]["error"] and requests(db) == []


def test_car_sold_between_summary_and_yes(chat, db, client, admin_headers, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))
    client.patch(f"/api/admin/vehicles/{car['id']}", json={"availability": "sold"}, headers=admin_headers)
    chat("yes", call("confirm_test_drive"), say("Sorry, it has just been sold."))
    assert "sold" in chat.script.results[-1]["error"] and requests(db) == []


def test_database_failure_on_confirm_is_reported_not_hidden(chat, db, make_vehicle, monkeypatch):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))

    def broken(*args, **kwargs):
        raise RuntimeError("database down")

    monkeypatch.setattr("app.services.test_drives.create_test_drive_request", broken)
    chat("yes", call("confirm_test_drive"), say("I could not save it, sorry."))
    assert chat.script.results[-1] == {"ok": False, "error": "The system could not complete this action right now."}
    assert requests(db) == []
    monkeypatch.undo()
    # The failed attempt voided that summary: a new one is shown before anything is saved.
    chat("try again", call("prepare_test_drive", **details(car)))
    assert requests(db) == []
    chat("yes", call("confirm_test_drive"))
    assert len(requests(db)) == 1


def test_ai_failure_after_saving_still_tells_the_customer(chat, db, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))
    res = chat("yes", call("confirm_test_drive"), AIServiceUnavailableError())
    assert res.status_code == 200
    [saved] = requests(db)
    content = res.json()["reply"]["content"]
    assert saved.reference in content and "will contact you to confirm" in content


def test_ai_failure_before_saving_shows_an_error_and_saves_nothing(chat, db, make_vehicle):
    make_vehicle()
    assert chat("book it", AIServiceUnavailableError()).status_code == 503
    assert requests(db) == []


def test_handover_during_booking_then_ai_resumes(chat, db, client, admin_headers, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)), say("Shall I send this request?"))
    chat("actually I want a person", call("request_human_handover", reason="Wants a person about a booking"),
         say("I have notified the team."))
    conv_id = chat.state["conversation_id"]
    # While a person is handling it the AI stays silent and books nothing.
    res = chat("yes")
    assert res.json()["reply"] is None and requests(db) == []
    assert client.post(f"/api/admin/conversations/{conv_id}/claim", headers=admin_headers).status_code == 200
    assert client.post(f"/api/admin/conversations/{conv_id}/messages",
                       json={"message": "Happy to help.", "client_message_id": "reply-0001"},
                       headers=admin_headers).status_code == 201
    assert client.post(f"/api/admin/conversations/{conv_id}/resume-ai", headers=admin_headers).status_code == 200

    # The summary from before the handover is void, so it is shown again first.
    chat("ok, please go ahead with that test drive", call("confirm_test_drive"), say("Let me show you again."))
    assert chat.script.results[-1]["ok"] is False and requests(db) == []
    chat("yes please continue booking", call("prepare_test_drive", **details(car)))
    chat("yes", call("confirm_test_drive"))
    assert len(requests(db)) == 1
    db.expire_all()
    assert db.query(Conversation).one().status == "active"
    assert db.query(Message).filter_by(conversation_id=db.query(Conversation).one().id).count() == 14


REFUSALS = ["maybe", "let me think", "okay, tell me more", "okay tell me more about the car", "not yet",
            "is it available?", "yes but make it 5pm", "what's the weather like", "no", "hmm", "later"]


@pytest.mark.parametrize("text", REFUSALS)
def test_anything_but_a_clear_yes_saves_nothing(chat, db, make_vehicle, text):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)))
    # Even a model that wrongly calls confirm cannot save.
    chat(text, call("confirm_test_drive"), say("unused"))
    assert chat.script.results[-1]["ok"] is False and requests(db) == []


@pytest.mark.parametrize("text", ["yes", "Yes please", "haan yes send it", "ok go ahead", "👍", "جی ہاں",
                                  "sure, that's correct. thank you"])
def test_clear_agreement_is_accepted(chat, db, make_vehicle, text):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)))
    chat(text, call("confirm_test_drive"), say("unused"))
    assert len(requests(db)) == 1


def test_an_older_summary_is_void_once_the_talk_moved_on(chat, db, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)))
    chat("what colour is it?", say("It is white. Would you like to see photos?"))
    chat("yes", call("confirm_test_drive"), say("Let me show the details again."))
    assert chat.script.results[-1]["ok"] is False and requests(db) == []


def test_switching_car_replaces_the_summary(chat, db, make_vehicle):
    first, second = make_vehicle(), make_vehicle(make="Honda", model="Civic", variant=None)
    chat("book it", call("prepare_test_drive", **details(first)))
    res = chat("the Civic instead", call("prepare_test_drive", **details(second)))
    assert "Honda Civic" in res.json()["reply"]["content"]
    chat("yes", call("confirm_test_drive"), say("unused"))
    [saved] = requests(db)
    assert str(saved.vehicle_id) == second["id"]


def test_the_summary_and_outcome_are_written_from_stored_data(chat, db, make_vehicle):
    car = make_vehicle()
    summary = chat("book it", call("prepare_test_drive", **details(car))).json()["reply"]["content"]
    assert "Nothing has been sent yet" in summary and "opening hours" in summary and "Ali Khan" in summary
    done = chat("yes", call("confirm_test_drive"), say("unused")).json()["reply"]["content"]
    [saved] = requests(db)
    assert saved.reference in done and "not a confirmed appointment" in done


def test_an_invented_reference_never_reaches_the_customer(chat, make_vehicle):
    make_vehicle()
    res = chat("did you book it?", say("Yes, your reference is TD-12345678."))
    assert "TD-12345678" not in res.json()["reply"]["content"]


def test_someone_else_with_the_same_phone_learns_nothing(chat, client, db, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car)))
    chat("yes", call("confirm_test_drive"), say("unused"))
    [saved] = requests(db)
    chat.script.queue.extend([call("prepare_test_drive", **details(car, customer_name="Other Person")),
                              say("That slot is already requested.")])
    res = client.post("/api/chat", json={"message": "book it, I'm Other Person, 0300 1234567",
                                         "session_id": "another-browser-123456789"})
    reply = res.json()["reply"]["content"]
    assert saved.reference not in reply and "Ali Khan" not in reply and len(requests(db)) == 1


def test_the_model_cannot_invent_a_name_or_number(chat, db, make_vehicle):
    car = make_vehicle()
    chat("book it", call("prepare_test_drive", **details(car, customer_name="Customer")), say("Your name?"))
    assert "the customer's name" in chat.script.results[-1]["error"]
    chat("book it", call("prepare_test_drive", **details(car, contact_number="0311 9999999")), say("Your number?"))
    assert "a contact number" in chat.script.results[-1]["error"] and requests(db) == []


def test_the_model_cannot_claim_a_booking_is_confirmed(chat, db, client, admin_headers, make_vehicle):
    car = make_vehicle()
    claim = "Your test drive for the Corolla is already booked."
    assert "Nothing is booked" in chat("am I booked?", say(claim)).json()["reply"]["content"]
    chat("book it", call("prepare_test_drive", **details(car)))
    chat("yes", call("confirm_test_drive"))
    reply = chat("so it is booked?", say(claim)).json()["reply"]["content"]
    assert "not confirmed yet" in reply and requests(db)[0].reference in reply
    honest = "Your request is received; it is not confirmed yet."
    assert chat("?", say(honest)).json()["reply"]["content"] == honest
    client.patch(f"/api/admin/test-drives/{requests(db)[0].id}", json={"status": "confirmed"}, headers=admin_headers)
    assert chat("now?", say("Your test drive is confirmed.")).json()["reply"]["content"] == "Your test drive is confirmed."
