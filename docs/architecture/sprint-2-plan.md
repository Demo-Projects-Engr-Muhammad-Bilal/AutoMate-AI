# Sprint 2 plan: Showroom Intelligence & Admin Dashboard

Date: 2026-12-11. Sprint goal (unchanged from `CLAUDE.md`): deliver an AI showroom
assistant that answers from real vehicle inventory and showroom documents, manages
test-drive requests and supports administration.

## Starting point (verified)

- Sprint 1 complete and live: Next.js on Vercel, FastAPI on Render, Supabase Postgres
  (`conversations`, `messages`), Gemini `gemini-3.5-flash` with fallback, LangGraph
  `prepare -> respond`, `handle_customer_message()` shared by all channels.
- Checked against the live project on 2026-12-11: `vector` 0.8.2 is available (installed into
  the `extensions` schema, which is on the search path), the `postgres` role can create
  Storage buckets and policies, Supabase Auth signs JWTs with ES256 and publishes a public
  JWKS, Gemini function calling works with `gemini-3.5-flash` (thought signatures must be
  sent back), and `gemini-embedding-001` returns one vector per input at 768 dimensions
  (vectors must be re-normalised). `gemini-embedding-2` merges a list of inputs into one
  vector, so it is not used for batch document embedding.

## Implementation order (dependency order)

| # | Feature | Tracker tasks | Depends on |
|---|---|---|---|
| 1 | Vehicle inventory: schema, admin CRUD API, public read API, agent tools `search_cars`, `get_car_details`, `compare_cars`, `check_availability` | s2t1–s2t4 | tool-calling agent loop |
| 2 | Knowledge base: PDF upload, validation, Supabase Storage, text extraction, chunking, Gemini embeddings, pgvector search, `search_knowledge_base` tool | s2t5, s2t6 | admin auth (upload is admin-only) |
| 3 | Test-drive workflow: validation, persistence, statuses, `create_test_drive_request` tool | s2t7 | vehicles |
| 4 | Admin: Supabase Auth login (through the backend), JWT verification, `admin_users` allow-list, dashboard overview, vehicle/test-drive/document/conversation screens | s2t8, s2t9 | 1–3 |
| 5 | Human handover: `request_human_handover` tool, conversation status `handover`, admin queue and resolve | s2t10 | admin conversations |
| – | Grounding validation across all of the above | s2t11 | all |

The agent graph becomes `START -> prepare -> agent <-> tools -> END` (at most 5 tool
rounds per customer message). Tools receive the conversation context from the backend,
never from the model, so the model cannot write a test-drive request into another
customer's conversation.

## Key design decisions

1. **Admin login goes through the backend.** `POST /api/admin/auth/login` calls Supabase
   Auth's password grant with the publishable key and only returns tokens to users listed
   in `admin_users`. No new Vercel variables are needed. Every admin API verifies the
   Supabase JWT (ES256 via JWKS, audience `authenticated`, issuer `<SUPABASE_URL>/auth/v1`)
   and then checks `admin_users`. Frontend route guards are convenience only.
2. **Storage uses the admin's own JWT.** The backend uploads PDFs to the private
   `knowledge-base` bucket with the signed-in admin's token; Storage RLS allows only
   `public.is_admin()`. The service-role key is not needed anywhere.
3. **Documents are processed in a background task** (Render free has no worker). Status:
   `uploaded -> processing -> ready | failed`, with a reprocess endpoint. Duplicate uploads
   are rejected by SHA-256.
4. **pgvector:** `document_chunks.embedding vector(768)` with an HNSW cosine index.
   Tests on SQLite store vectors as JSON and rank in Python.
5. **New tables have RLS enabled and no policies**; only the backend (database owner)
   reads or writes them.
6. **No invented data.** The live database is not seeded with vehicles or documents.
   Live verification uses records clearly marked as test data and removes them afterwards;
   real inventory is entered by the showroom through the admin dashboard.
7. **Test drives are never confirmed by the agent.** New requests have status `new`; only
   an admin can move them to `contacted`, `confirmed`, `completed` or `cancelled`.
8. **Dates** are resolved in `SHOWROOM_TIMEZONE` (default `Asia/Karachi`); the prompt
   carries today's date so "tomorrow" works, and the backend rejects past dates.

## Acceptance checks

Each sprint-2 acceptance criterion in `CLAUDE.md` maps to automated tests in
`apps/api/tests` and `apps/web/src`, plus a live run against Supabase and Gemini recorded
in `docs/testing/sprint-2.md`.

## Needs from the showroom owner

- `SUPABASE_PUBLISHABLE_KEY` (public key) in `apps/api/.env` and on Render, plus
  `SUPABASE_URL` on Render.
- An admin user created in Supabase Auth with a password only they know; the backend
  grants admin rights with `scripts/grant_admin.py <email>`.
