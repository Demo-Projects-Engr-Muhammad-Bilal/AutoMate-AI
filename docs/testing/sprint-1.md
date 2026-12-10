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

## Local machine note

This PC's Windows Application Control policy blocks some unsigned compiled Python
extensions in the virtualenv (SQLAlchemy's Cython modules and `psycopg-binary`). Locally:
- SQLAlchemy was reinstalled as pure Python:
  `DISABLE_SQLALCHEMY_CEXT=1 pip install --force-reinstall --no-deps --no-binary sqlalchemy sqlalchemy`
- PostgreSQL is reached with the pure-Python `pg8000` driver (`postgresql+pg8000://...`).
Render and other machines use the normal wheels and `psycopg`.
