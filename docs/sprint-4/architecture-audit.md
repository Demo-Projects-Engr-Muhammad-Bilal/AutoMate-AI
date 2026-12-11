# Sprint 4 Phase 1: architecture audit and baseline

Date: 2026-12-11. Status: **provisional**. The Sprint 4 brief had not reached the build thread when
this was written, so this audit is scope-independent (what exists, what is risky). It will be
revised once the brief arrives. `CLAUDE.md` limits the project to three sprints; Sprint 4 needs the
owner's explicit approval, which the coordinator reports but the build thread has not seen verbatim.

## Baseline (measured)

| Item | Result |
|---|---|
| Repository | 27 commits on `main`; monorepo `apps/api` (FastAPI, ~2.7k lines), `apps/web` (Next.js), `supabase/migrations` (3), `docs`, `scripts` |
| Backend tests | 121 passed (`pytest`, SQLite; external services mocked) |
| Frontend tests | 30 passed (`vitest`); `tsc --noEmit`, ESLint and `next build` clean |
| Live API | `/health` ok: database ok, Gemini configured, Cloudinary configured, WhatsApp receive and send configured |
| Live website | Chat, galleries, admin dashboard verified in Sprint 2 |
| Sprint state | Sprints 1 and 2 complete; Sprint 3: code, migration and docs done and deployed, live WhatsApp verification pending (Meta webhook subscription on the owner's side) |

## Architecture as built

Next.js (Vercel) → FastAPI (Render free) → shared `handle_customer_message` → LangGraph tool loop
(Gemini) → tools (inventory, RAG, test drives, handover, photos) → Supabase Postgres + pgvector.
WhatsApp enters through a signed webhook into the same function. Admin uses Supabase Auth
(JWT verified by the backend, plus `admin_users` allow-list). Images are in Cloudinary, PDFs in a
private Supabase bucket.

## Findings

Severity: H = fix before wider use, M = should fix, L = nice to have.

| # | Area | Finding | Sev |
|---|------|---------|-----|
| 1 | Abuse / cost | The public `POST /api/chat` has no rate limit or per-session cap. Each call can cost several Gemini requests; free-tier quota (and later paid cost) can be exhausted by one script | H |
| 2 | WhatsApp reliability | Replies run in a FastAPI background task on a free Render instance. If the instance restarts or sleeps mid-task, the inbound row stays `received`/`processing` and the customer gets no reply; nothing re-drives it | H |
| 3 | Quality gate | No CI: tests, lint and build only run on the developer's PC; deploys are triggered by every push to `main` | M |
| 4 | Admin login limiter | In-memory (5 per 5 min); resets on restart and is per-instance | M |
| 5 | Observability | Logs only; no error tracking, no metrics (latency, Gemini failures, fallback-model rate), no alert when `/health` degrades | M |
| 6 | Test fidelity | Tests run on SQLite; production is Postgres with pgvector. RAG similarity, JSONB and `truncate` paths are only exercised by the live verification scripts | M |
| 7 | Agent evaluation | No repeatable evaluation set for answer quality (grounding, refusals, handover, photo requests). Quality is checked by hand | M |
| 8 | Customer data | Conversations and WhatsApp numbers are stored indefinitely; no retention or deletion tool; admins see full numbers | M |
| 9 | Admin session | Admin tokens live in `sessionStorage` (readable by any XSS). Markdown rendering skips raw HTML, which reduces the risk, but there is no Content-Security-Policy | M |
| 10 | Cold starts | Render free sleeps; first reply can take about a minute. A website warm-up ping exists, WhatsApp has none | L |
| 11 | Demo data | The 10 vehicles and the sample PDF are demo content | L |
| 12 | Docs | Sprint docs are accurate; no single operations runbook (rotate keys, redeploy, restore, token expiry for the Meta temporary token) | L |

## Proposed implementation sequence (provisional)

1. CI (GitHub Actions): backend tests, frontend tests, lint, types, build on every push and PR (#3).
2. Rate limiting on `/api/chat` and the webhook, per session/IP/number, persisted (#1, #4).
3. WhatsApp reliability: re-drive stuck inbound rows (startup sweep and an admin retry), keep the
   reply path idempotent (#2).
4. Agent evaluation set run against the live model with a pass/fail report (#7).
5. Observability: structured request/outcome logs, a status page section in the admin (#5).
6. Retention and privacy controls for conversations (#8); CSP headers on the web app (#9).
7. Postgres-backed test run in CI (#6) and a short operations runbook (#12).

Items 1-3 are the highest value. Anything the brief asks for that is not on this list takes priority.
