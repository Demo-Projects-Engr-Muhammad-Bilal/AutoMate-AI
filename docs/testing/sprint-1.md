# Sprint 1 test evidence

Run on 2026-12-10, Windows 11, Python 3.14.6, Node 24.18.0.

## Automated tests

| Suite | Command | Result |
|---|---|---|
| Backend (SQLite) | `cd apps/api && .venv/Scripts/python -m pytest -q` | 17 passed |
| Backend (PostgreSQL 16 + pgvector, Docker) | same, with `TEST_DATABASE_URL=postgresql+pg8000://postgres:localdev@127.0.0.1:54329/automate` | 17 passed |
| Frontend unit/component | `cd apps/web && npm test` | 8 passed |
| Frontend typecheck / lint | `npm run typecheck`, `npm run lint` | clean |
| Frontend production build | `npm run build` | succeeded |

Backend tests cover: health check, new and continued conversations, history loaded from
the database, conversation privacy per session, 404 on unknown conversations, input
validation, AI rate-limit handling (user message kept, no fake reply), CORS allow/deny,
LangGraph node order and history trimming, the anti-fabrication system prompt, refusal of
the mock provider in production, Supabase URL driver normalisation, and Gemini error
mapping (429, 5xx, timeouts, empty replies) with the Google client faked.

**Mocked vs real:** no test calls the real Gemini API; no Gemini key was available.

## Migration check

`supabase/migrations/20261210000001_conversations.sql` applied twice to a local
`pgvector/pgvector:pg16` container: the second run made no changes (idempotent).

## Manual end-to-end check (browser)

Backend on :8000 (`LLM_PROVIDER=mock`, local PostgreSQL), frontend on :3000.

1. Clicked a suggestion, then typed a follow-up: both replies shown; the second reported
   "message 2", proving history came from the database.
2. Reloaded the page: the conversation was restored.
3. Rows confirmed in PostgreSQL (`website` channel, user/assistant roles, provider metadata).
4. Stopped the backend and sent a message: friendly error with Retry shown.
   *Bug found:* reloading during the outage discarded the saved conversation. Fixed so only
   a 404 clears it; two regression tests added.
5. Restarted the backend and pressed Retry: reply shown, message not duplicated.
6. Checked the 375px mobile layout.
7. With `LLM_PROVIDER=gemini` and no key: `/health` reports `llm_configured: false` and chat
   returns 503 `ai_unavailable` with a readable message.

## Not yet verified (needs credentials)

- A real Gemini reply (needs `GEMINI_API_KEY`).
- Connection to the Supabase project (needs its `DATABASE_URL`).
- Render and Vercel deployments.

GitHub: pushed to the private repository `Demo-Projects-Engr-Muhammad-Bilal/AutoMate-AI` (branch `main`) on 2026-12-10; the remote head matched the local commit and no `.env` file is in the repository.

## Local machine note

This PC's Windows Application Control policy blocks some unsigned compiled Python
extensions in the virtualenv (SQLAlchemy's Cython modules and `psycopg-binary`). Locally:
- SQLAlchemy was reinstalled as pure Python:
  `DISABLE_SQLALCHEMY_CEXT=1 pip install --force-reinstall --no-deps --no-binary sqlalchemy sqlalchemy`
- PostgreSQL is reached with the pure-Python `pg8000` driver (`postgresql+pg8000://...`).
Render and other machines use the normal wheels and `psycopg`.

## Real-service verification (2026-12-10, after credentials were added)

Credentials were checked for format only; no value was printed or logged.

| Check | Result |
|---|---|
| Gemini key | Valid. Listed 27 text models; `gemini-3.5-flash` is available. |
| Gemini availability | All `gemini-3.x-flash` models returned **503 "high demand"** at first; `gemini-3.5-flash-lite` answered. Fixed by adding retries and a fallback model (below). |
| Supabase connection | Connected to PostgreSQL 17 through the session pooler. |
| Supabase TLS | **Was unencrypted** (the pg8000 driver doesn't use TLS by default). Fixed; the client socket is now TLS 1.3. |
| Migration | Applied to Supabase; a second run skipped it. `conversations`, `messages` and `schema_migrations` all have RLS enabled. |
| Backend tests against Supabase | 23 passed (`TEST_DATABASE_URL` = Supabase URL; tables were empty beforehand). |
| Backend tests (SQLite) / frontend tests | 23 passed / 8 passed |
| End-to-end in browser (real Gemini + Supabase) | 3 messages: general question answered; price question refused without inventing a price; "which car did I ask about?" answered correctly from stored history. 6 rows stored in Supabase with `provider = gemini`. |
| Resilience seen live | One turn hit a 503 and succeeded on retry; one turn timed out on `gemini-3.5-flash` after 20 s and was answered by the fallback `gemini-3.5-flash-lite`. |

Fixes made during verification:
1. `GeminiClient` now retries 500/502/503/504 (2 attempts, short backoff), then tries
   `GEMINI_FALLBACK_MODELS` (default `gemini-3.5-flash-lite`). A 429 moves straight to the
   next model; 400/401/403 are not retried. Request timeout lowered from 30 s to 20 s.
2. Every non-local PostgreSQL connection is encrypted (equivalent to `sslmode=require`).
   Setting `DATABASE_SSL_ROOT_CERT` to Supabase's CA file enables full certificate checks.
3. `scripts/apply_migrations.py` now uses the backend's own engine (same driver and TLS),
   so it works on this PC.
4. System prompt: the assistant no longer offers to take contact details or arrange
   callbacks, because nothing stores them until Sprint 2.

Known limitations: Gemini Flash models were under heavy load during testing, so a reply can
take 20-30 s when the primary model times out and the fallback answers. Note that
`pg_stat_ssl` reports the pooler's internal connection, not the client's, so check TLS on
the client socket.

## Render deployment check (2026-12-10)

Live backend: https://automate-ai-api.onrender.com

| Check | Result |
|---|---|
| `GET /health` | 200 `{"status":"ok","environment":"production","database":"ok","llm_provider":"gemini","llm_configured":true}` |
| `/docs` in production | 404 (hidden, as intended) |
| Real chat (`POST /api/chat`, price question) | 200 in 7.7 s. Real Gemini reply that declined to invent a price. |
| Persistence | `GET /api/conversations/{id}` with the same session returned `website`, roles `[user, assistant]` |
| Privacy | the same conversation with a different session id returned 404 |
| CORS | an unknown origin got no `Access-Control-Allow-Origin` header |

First deploy failed: every `/health` returned 503 because of a trailing space in Render's
`DATABASE_URL` (`database "postgres " does not exist`). Fixed by stripping whitespace in
settings and logging a sanitized database error on failed health checks.

Tracker task "Deploy initial frontend and backend" stays unchecked until the Vercel
frontend is deployed and verified against this backend.

## Final Sprint 1 acceptance (2026-12-11)

Website: https://web-psi-brown-20.vercel.app · API: https://automate-ai-api.onrender.com

| Acceptance criterion | Evidence | Result |
|---|---|---|
| Monorepo properly structured | `apps/web`, `apps/api`, `supabase/`, `docs/`, `scripts/` in one GitHub repo | Pass |
| Frontend starts / builds | `npm run build` succeeds; Vercel serves the site | Pass |
| Backend starts | Render service Live; `/health` 200 in production mode | Pass |
| Database connection works | `/health` reports `database: ok`; TLS 1.3 to Supabase | Pass |
| Gemini integration works | Live replies stored with `provider = gemini` (no mock replies in Supabase) | Pass |
| LangGraph workflow executes | Every reply goes through the `prepare -> respond` graph | Pass |
| Website sends messages to backend | Live chat from the Vercel site; CORS allows only the exact Vercel origin | Pass |
| Backend returns AI responses | Gemini answers in about 3-15 s when the server is warm | Pass |
| Conversations and messages persisted | Rows checked in Supabase for each live test conversation | Pass |
| History restored after reload | Reloading the Vercel site restored the conversation from the API | Pass |
| Relevant tests pass | Backend 34 passed (SQLite; earlier suite also passed against Supabase), frontend 11 passed, typecheck, lint, build | Pass |
| No critical known errors | Cold-start timeout found and fixed (see below) | Pass |

Issue found during acceptance: the first message after Render's free server had slept
overnight timed out at 45 s ("couldn't reach"); Retry then worked. Fix (commit 75357ae):
the page pings `/health` on load to start waking the server, requests wait up to 90 s,
and a "starting up" note appears after 8 s. Verified live: a fresh visit sent the wake-up
ping, the chat answered, and a reload restored it.

Known limitations (not blockers):
- Render free tier sleeps after inactivity; the first reply after a sleep can take about a minute.
- Gemini Flash models are sometimes overloaded; the backend retries and falls back to
  `gemini-3.5-flash-lite`, which can make a reply take 20-30 s.
- The assistant has no inventory, documents or booking tools yet (Sprint 2), so it says so
  and refers customers to the showroom.
