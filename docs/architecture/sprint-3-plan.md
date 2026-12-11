# Sprint 3 plan: WhatsApp integration and finalization

Goal: customers can talk to the same showroom assistant on WhatsApp, alongside the website, using
the same backend, agent, tools, database and knowledge base.

## Discovery findings

- The conversation model already had a `channel` field (`website` | `whatsapp`) and `customer_ref`.
- `handle_customer_message` runs the shared LangGraph agent for any channel. Tools (inventory,
  RAG, test drives, handover) take the channel from the backend, so they work unchanged.
- No WhatsApp transport existed. Provider: official Meta WhatsApp Cloud API (as in `CLAUDE.md`).
- External dependencies: a Meta developer app with WhatsApp, a test number, an access token, the
  phone number ID, the app secret and a verify token (see `docs/deployment/whatsapp-setup.md`).

## User stories and acceptance criteria

| Story | Acceptance criteria |
|---|---|
| As a customer I can message the showroom on WhatsApp and get an answer | Text from a verified number reaches the shared agent; the reply arrives on WhatsApp |
| As a customer I get real stock, prices and showroom info | Inventory and RAG answers on WhatsApp match the website and the database |
| As a customer I can see car photos on WhatsApp | Photos are sent as WhatsApp image messages from the car's database record |
| As a customer I can request a test drive or a human | Requests and handovers are stored; my WhatsApp number is used as the contact number |
| As an admin I can review WhatsApp conversations | WhatsApp conversations appear in Admin → Conversations with the number and delivery status |
| As the owner I need it secure and reliable | Only Meta-signed events are accepted; duplicate deliveries are ignored; failures are recorded and the customer gets an apology |

## Tasks (tracker `s3t1`–`s3t9`)

1. Configure Meta WhatsApp Business Cloud API: needs the owner's Meta app and credentials.
2. Webhook verification: `GET /api/whatsapp/webhook` handshake, `X-Hub-Signature-256` check on POST.
3. Shared agent: inbound messages run `handle_customer_message(channel="whatsapp")` in a background task.
4. Outgoing responses: Cloud API client with retries, WhatsApp formatting, photos as images, statuses.
5. Unified records: one conversation per number until closed; `whatsapp_messages` log for dedupe and delivery.
6. End-to-end testing: automated tests with a fake sender; live test with Meta's test number.
7. Security and error handling: signature, size limit, dedupe, allow-list option, failure replies, no secrets in logs.
8. Deployment and configuration: migration, Render variables, health flags, setup guide.
9. Documentation and final demonstration.

Tasks 1, 6 (live part), 8 (live webhook) and 9 depend on the Meta credentials.
