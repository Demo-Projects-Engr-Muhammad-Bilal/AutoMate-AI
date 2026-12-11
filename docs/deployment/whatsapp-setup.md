# WhatsApp Cloud API setup (Meta test environment)

The backend already contains the WhatsApp channel. It only needs a Meta app and four values.
Nothing here costs money in Meta's test environment, which can message up to 5 verified
recipient numbers from a Meta-provided test number.

## 1. Create the Meta app (owner, in the browser)

1. Go to https://developers.facebook.com → **My Apps** → **Create app**. Choose the use case
   that includes **WhatsApp** (Business type), and connect or create a Meta Business portfolio.
2. In the app, open **WhatsApp → API Setup** (sometimes called "Quickstart / Getting started").
   Meta shows a **test phone number**, its **Phone number ID**, and a **temporary access token** (valid 24 h).
3. Under **To**, add your own WhatsApp number as a recipient and confirm the code Meta sends.
   In test mode only these verified numbers (max 5) can receive replies.

## 2. Put the values on the backend (never in chat, never in Vercel)

Add to `apps/api/.env` for local runs and to **Render → automate-ai-api → Environment**:

| Variable | Where to find it |
|---|---|
| `WHATSAPP_ACCESS_TOKEN` | API Setup → temporary access token (24 h). For lasting use: Business settings → System users → generate a token with `whatsapp_business_messaging` and `whatsapp_business_management` |
| `WHATSAPP_PHONE_NUMBER_ID` | API Setup → "Phone number ID" (a long number, not the phone number itself) |
| `WHATSAPP_VERIFY_TOKEN` | Any long random string you make up (e.g. from a password generator) |
| `WHATSAPP_APP_SECRET` | App settings → Basic → App secret → Show |

Optional: `WHATSAPP_ALLOWED_NUMBERS` (comma-separated, with country code) limits who the bot answers.
Click **Save, rebuild, and deploy** on Render. `GET /health` then shows
`"whatsapp": {"receive_configured": true, "send_configured": true}`.

## 3. Connect the webhook

In the app: **WhatsApp → Configuration → Webhook → Edit**:

- Callback URL: `https://automate-ai-api.onrender.com/api/whatsapp/webhook`
- Verify token: the same `WHATSAPP_VERIFY_TOKEN` value
- Click **Verify and save** (wake the Render service first by opening `/health`, because the
  free instance may be asleep). Then under **Webhook fields**, **Subscribe** to `messages`.

## 4. Test

Send "Hi" from your verified WhatsApp number to the test number. The reply comes from the same
assistant as the website. Check Admin → Conversations (filter: WhatsApp).

## How it works

- `GET /api/whatsapp/webhook` answers Meta's verification handshake only with the right verify token.
- `POST /api/whatsapp/webhook` rejects any event without a valid `X-Hub-Signature-256` (HMAC-SHA256 of
  the raw body with the app secret), returns 200 at once and answers in a background task.
- Each WhatsApp message id is stored in `whatsapp_messages`; Meta's re-deliveries are ignored.
- A customer's number maps to one ongoing conversation (until an admin closes it); the same
  LangGraph agent, tools, RAG, test drives and human handover are used as on the website.
- Replies are converted to WhatsApp formatting; car photos are sent as image messages (up to 5).
- Delivery statuses (sent, delivered, read, failed) are stored and shown in Admin → Conversations.
- The bot only replies to customers who message first, inside WhatsApp's 24-hour customer-service
  window; it never sends unsolicited or template messages.
- The Graph API version is configurable (`WHATSAPP_GRAPH_VERSION`); check Meta's changelog when upgrading.
