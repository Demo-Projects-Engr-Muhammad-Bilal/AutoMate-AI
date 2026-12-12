# WhatsApp verification

**Status: the live end-to-end test has not been run.**

On 2026-12-12 the Graph API refused the access token (`401`, code 190, subcode 463: session expired on
2026-12-11). The message log also shows a failed outgoing reply that day. Until the token is replaced,
the assistant receives messages but cannot answer them.

## To unblock (owner)

1. In Meta Business Settings, create a System User token that does not expire, with
   `whatsapp_business_messaging` and `whatsapp_business_management`.
2. Put it in `WHATSAPP_ACCESS_TOKEN` in Render and in `apps/api/.env`.
3. Send the test messages from your own phone, which must be on the test number's recipient list.

## Checklist

| # | Item | Automated tests | Live |
|---|---|---|---|
| 1 | Incoming message | Pass | Pending |
| 2 | Signature verification | Pass | Refusal of unsigned and wrong signatures verified |
| 3 | AI response | Pass | Pending (token) |
| 4 | Inventory search | Pass | Pending |
| 5 | Booking summary | Pass | Pending |
| 6 | Explicit confirmation | Pass | Pending |
| 7 | Saved booking and TD reference | Pass | Pending |
| 8 | Human handover | Pass | Pending |
| 9 | Admin reply to WhatsApp | Pass | Pending |
| 10 | AI resumes | Pass | Pending |
| 11 | Delivery status callbacks | Pass | Pending |
| 12 | Duplicate webhooks | Pass | Pending |

Sprint 3 recorded informal live replies before the token expired; they do not count for this checklist.

New in this sprint: if a restart interrupts a message, the next start sends the customer one apology
asking them to send it again (messages from the last 23 hours).
