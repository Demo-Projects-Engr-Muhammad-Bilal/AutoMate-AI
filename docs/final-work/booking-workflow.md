# Test-drive booking workflow

## Before

The model called one tool, `create_test_drive_request`, which saved at once. "Confirm with the customer first" was only an instruction in the prompt. A customer could not change or cancel a request in chat, got no reference number, and duplicate protection only covered the same conversation.

## After

```text
customer wants a test drive
  -> prepare_test_drive         validates, lists what is missing, saves NOTHING
  -> assistant shows a summary and asks "Shall I send this request?"
customer agrees (a new message)
  -> confirm_test_drive         takes no arguments; saves exactly the summary
  -> reply with reference TD-XXXXXXXX; the team confirms the appointment
```

What the backend enforces, whatever the model does:

| Rule | How |
|---|---|
| Preparing a summary never writes a booking | `prepare_*` only validates; the summary is stored in the reply's metadata |
| A later, separate, clear "yes" is required | `confirm_test_drive` checks the customer's latest message word by word (`services/confirmation.py`). "maybe", "let me think", "okay, tell me more", questions, "yes, but at 5" and other topics are refused and the summary is shown again |
| Confirmation is bound to the exact details | only the summary in the assistant's immediately previous reply can be confirmed, confirm takes no arguments, and any changed detail produces a new summary. Anything said in between voids the old one |
| The customer sees exactly what will be saved | the summary and the saved result are written by the backend from the data, not by the model |
| Values are valid | name, phone (7 to 15 digits), date (today to 90 days ahead, not a past time today), car active and not sold; checked again at confirm time |
| No duplicates | the conversation row is locked while confirming; identical requests from different chats are serialised with a PostgreSQL advisory lock; WhatsApp message ids are processed once |
| Unique, real reference | `TD-` plus 8 characters of the request id, checked for clashes when created. A reference the model writes that the customer does not own is replaced before sending |
| Change and cancel are confirmed too | only for requests from the same channel and the same browser session or WhatsApp number; a changed request returns to status `new` with a note for staff |
| Opening hours are not promised | every summary says the time is a preferred time that the team confirms |
| Success is never invented | a failed save returns `ok: false`; if the AI fails after a successful save the customer still gets the stored details |

The strict word list will sometimes refuse a genuine agreement phrased in an unusual way (for example "that works for me"). The customer is then shown the summary again and asked to reply yes. That direction of error is intentional.

On WhatsApp the sender's number is used automatically. No database migration was needed: the pending summary and the outcome live in `messages.metadata` (`booking_draft`, `booking_result`). The reference is derived from the request id and is shown on the admin test-drives screen.

A request is never "confirmed" by the assistant. Only staff change the status.

## Code

- `apps/api/app/services/bookings.py`: prepare, confirm, cancel and the backend-written summary and result.
- `apps/api/app/services/confirmation.py`: the strict yes-check.
- `apps/api/app/services/test_drives.py`: validation, duplicate check, create, change, cancel.
- `apps/api/app/tools/test_drive.py`: the four agent tools (`prepare_test_drive`, `prepare_test_drive_cancellation`, `confirm_test_drive`, `get_test_drive_requests`).
- `apps/api/tests/test_booking_flow.py`: multi-turn tests through the chat endpoint.
- `apps/api/tests/test_booking_parity.py`: the same journey on the website and through the signed WhatsApp webhook.
- `apps/api/tests/test_booking_concurrency.py`: simultaneous confirmations (PostgreSQL only).

## Limits

- No opening hours or calendar exist in the system, so the assistant does not say a slot is free and accepts any time of day. Staff confirm or reschedule. Adding business hours and slot capacity is a business decision.
- The yes-check understands English, a little Roman Urdu and a few Urdu words. Agreement in other wording is asked again.
- The phone number is checked for shape, not ownership.
- No automatic message is sent to the customer when staff change a status.
