# Rate limiting and request limits

## How it works

- Enforced by the backend (`apps/api/app/services/rate_limit.py`); the website adds no rules of its own.
- Counters are stored in the `rate_limits` table in Supabase PostgreSQL, so they are shared by every
  instance and survive restarts. All rules of a request are counted in one atomic upsert.
- Fixed windows. A short burst across a window boundary can briefly reach up to twice a limit.
- If the counter storage fails, the same rules run on in-process counters and an error is logged.
- A refused request gets `429`, the code `rate_limited` and a `Retry-After` header (exposed to the browser).
- Only salted SHA-256 hashes are stored or logged, never an IP address, session id or phone number.
  Log line: `Rate limited scope=chat-ip window=60s key=1a2b3c4d`.
- The client address is read from `CF-Connecting-IP`, which the proxy in front of Render sets itself,
  so a forged `X-Forwarded-For` does not reset a limit.

## Default limits

Rules are written `count/seconds`. Set the variable in Render to change one; an empty value disables it.

| Variable | Default | Counted per |
|---|---|---|
| `RATE_LIMIT_CHAT_IP` | `10/60,60/3600,200/86400` | IP, website chat messages |
| `RATE_LIMIT_CHAT_SESSION` | `4/10,8/60,60/3600` | browser session |
| `RATE_LIMIT_CHAT_REPEAT` | `3/60` | identical text in one session |
| `RATE_LIMIT_CHAT_NEW_IP` | `10/3600,30/86400` | IP, new conversations |
| `RATE_LIMIT_AI_GLOBAL` | `1500/86400` | whole site, website and WhatsApp together |
| `RATE_LIMIT_WHATSAPP` | `8/60,60/3600,200/86400` | customer number |
| `RATE_LIMIT_PUBLIC_READ` | `120/60` | IP, vehicle list and chat history |
| `RATE_LIMIT_ADMIN_IP` | `600/60` | IP, admin API |

Other controls: `RATE_LIMIT_ENABLED` (default `true`), `RATE_LIMIT_SALT`, `CLIENT_IP_HEADER`.

Admin sign-in and password reset keep their own limit of 5 attempts per 5 minutes, per IP and per email,
now counted in the same shared table.

On WhatsApp, a number over its limit receives one "please slow down" message per window and no AI reply.
Messages in a conversation that a person is handling are always stored.

Shared addresses (mobile networks, offices) share the IP limits. Raise `RATE_LIMIT_CHAT_IP` if real
customers are refused.

## Size limits

| What | Limit | Setting |
|---|---|---|
| Chat message | 2000 characters | fixed in the request schema |
| Request body | 64 KB | fixed |
| PDF upload | 10 MB, 300 pages, 600 passages | `MAX_UPLOAD_MB` |
| Vehicle image | 5 MB | fixed |
| WhatsApp webhook body | 1 MB | fixed |
| History sent to the model | 30 messages and 24,000 characters | `MAX_HISTORY_MESSAGES`, `MAX_HISTORY_CHARS` |

## Evidence

- Automated: `apps/api/tests/test_rate_limit.py`, including 40 parallel requests against PostgreSQL where
  exactly 10 passed a limit of 10.
- Live (2026-12-12): one session got `429` with `Retry-After`; rotating session ids with forged
  `X-Forwarded-For` values got `429` after ten requests; a forged `CF-Connecting-IP` was refused by the
  proxy with `403`; a 70,000 byte body got `413`. The probes used unknown conversation ids, so they
  used no Gemini quota.
- The first release added about 3 seconds per chat message (one database transaction per rule). It was
  fixed the same day by counting all rules in one statement, and measured again live.
