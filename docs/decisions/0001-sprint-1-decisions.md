# ADR 0001: Sprint 1 technical decisions

Date: 2026-12-10. Status: accepted.

1. **Synchronous SQLAlchemy 2.0, not the Supabase client SDK.** The backend owns all
   business logic and talks to Postgres directly. FastAPI runs sync endpoints in a
   thread pool, which is plenty for free-tier traffic and keeps code simple. Pool size is
   kept small (3 + 2) for Render free and Supabase connection limits.
2. **SQL migrations in `supabase/migrations`, applied with `scripts/apply_migrations.py`**
   (or pasted into the Supabase SQL editor). Tests on SQLite use `create_all`; the same
   tests also run against PostgreSQL via `TEST_DATABASE_URL`.
3. **`LLMClient` protocol with a Gemini implementation and an offline mock.** The mock lets
   the full flow be tested without a key and is refused when `APP_ENV=production`. Replies
   it produces are prefixed `[mock assistant]` and stored with `metadata.provider = "mock"`,
   so they can never be mistaken for Gemini output.
4. **Gemini model is configuration, not code.** Default `gemini-3.5-flash`; confirm it with
   `scripts/list_gemini_models.py` once a key exists, because model ids change often.
5. **Anonymous website sessions.** The browser generates a random id; a conversation can
   only be continued or read with the id that created it. Admin access arrives with
   Supabase Auth in Sprint 2.
6. **Customer message is committed before the AI call.** If Gemini fails, nothing is lost
   and no fake assistant reply is stored.
7. **No `@vitejs/plugin-react` in frontend tests.** Its current release has a Babel 8 peer
   conflict; Vitest's built-in JSX transform is enough.
8. **Gemini retry and fallback.** Live testing showed Flash models returning 503 under load.
   The client retries transient errors, then falls back to `GEMINI_FALLBACK_MODELS`.
9. **TLS for every remote database connection.** Encrypted by default (`sslmode=require`
   equivalent); full verification is available through `DATABASE_SSL_ROOT_CERT`.
