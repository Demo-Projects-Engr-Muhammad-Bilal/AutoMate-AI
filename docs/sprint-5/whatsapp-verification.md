# WhatsApp verification

**Status: live end-to-end test passed on 2026-12-12**, with the owner's own phone as the test recipient.

Earlier that day the access token had expired (`401`, code 190, subcode 463) and replies were failing.
The owner replaced it in Render; the test below was run afterwards. The token's expiry date has not been
checked: if it is a temporary token it will stop working again. Use a System User token that does not expire.

| # | Item | Automated tests | Live evidence |
|---|---|---|---|
| 1 | Incoming message | Pass | Received and processed |
| 2 | Signature verification | Pass | Signed messages accepted; unsigned and wrong signatures refused (401) |
| 3 | AI response | Pass | Replies delivered |
| 4 | Inventory lookup | Pass | The booking summary named the 2015 Toyota Aqua from stock |
| 5 | Booking summary | Pass | Summary sent with "Nothing has been sent yet" |
| 6 | Explicit confirmation | Pass | Saved only after the customer replied "Yes" |
| 7 | Saved booking and reference | Pass | TD-D332CBBA, status New |
| 8 | Human handover | Pass | A request for a person paused the AI |
| 9 | Admin reply to WhatsApp | Pass | Staff reply seen in the inbox and on the phone |
| 10 | AI resumes | Pass | After Resume AI the assistant handled the booking |
| 11 | Delivery status callbacks | Pass | Outgoing messages show `read` |
| 12 | Duplicate webhooks | Pass | A correctly signed replay of a processed message id returned 200 and added no rows |

TD-D332CBBA is a test booking (name "Ali", the owner's number) and should be set to Cancelled.

A restart during a message now sends the customer one apology asking them to send it again (messages
from the last 23 hours). This path is covered by automated tests only.
