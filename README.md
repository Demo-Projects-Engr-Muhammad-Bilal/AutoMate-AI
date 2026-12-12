# AutoMate AI

AI customer assistant for a car showroom. Customers chat on the website (and, from
Sprint 3, WhatsApp); both channels share one FastAPI backend, one LangGraph agent
powered by Google Gemini, and one Supabase PostgreSQL database.

Progress is tracked in [`index.html`](index.html). Project rules are in [`claude.md`](claude.md).

## Features

- Website chat with loading, error and retry states, and conversation restore on reload
- Shared LangGraph tool-calling agent on Gemini; every fact comes from backend tools:
  `search_cars`, `get_car_details`, `compare_cars`, `check_availability`,
  `prepare_test_drive`, `prepare_test_drive_cancellation`, `confirm_test_drive`, `get_test_drive_requests`,
  `search_knowledge_base`, `request_human_handover`
- Vehicle inventory with admin CRUD and a public read-only API
- Knowledge base: PDF upload to private Supabase Storage, text extraction, chunking,
  Gemini embeddings and pgvector similarity search (RAG)
- Test-drive requests saved only after the customer's clear yes (see `docs/final-work/booking-workflow.md`),
  never auto-confirmed, with admin status management
- WhatsApp channel on the same agent
- Human handover queue for conversations the assistant should not handle alone
- Admin dashboard at `/admin`: Supabase Auth sign-in, backend-enforced admin allow-list,
  overview, vehicles, test drives, conversations, documents
- Offline mock LLM and embeddings for tests (refused in production)

Coming next: WhatsApp channel (Sprint 3). Plan: [docs/architecture/sprint-2-plan.md](docs/architecture/sprint-2-plan.md).

## Stack

Next.js 16 · TypeScript · Tailwind CSS v4 · shadcn/ui · Python · FastAPI · LangGraph ·
Gemini API · Supabase PostgreSQL (+ pgvector) · Vercel · Render

## Repository layout

```text
apps/web/              Next.js website (chat UI + /admin dashboard) -> Vercel
apps/api/              FastAPI backend + agent         -> Render
  app/api/routes/      HTTP endpoints
  app/agents/          LangGraph workflow and prompts
  app/services/        conversation, LLM, inventory, RAG, auth, storage services
  app/tools/           agent tools (inventory, test drive, knowledge base, handover)
  app/models/          SQLAlchemy models
  tests/               pytest suite
supabase/migrations/   SQL schema migrations
scripts/               migrations, admin grant, Gemini model check, live Sprint 2 check
docs/                  architecture, decisions, testing, deployment
render.yaml            Render blueprint for the backend
```

## Local setup

Prerequisites: Python 3.12+, Node 20+, Docker (for a local PostgreSQL) or a Supabase project.

### Database

```bash
docker run -d --name automate-ai-postgres -e POSTGRES_PASSWORD=localdev -e POSTGRES_DB=automate \
  -p 127.0.0.1:54329:5432 pgvector/pgvector:pg16
DATABASE_URL=postgresql+pg8000://postgres:localdev@127.0.0.1:54329/automate   apps/api/.venv/Scripts/python scripts/apply_migrations.py
```

### Backend

```bash
cd apps/api
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt     # .venv/bin/pip on macOS/Linux
cp ../../.env.example .env                             # then edit the backend values
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Use `LLM_PROVIDER=mock` and `EMBEDDING_PROVIDER=mock` to run without a Gemini key. Admin sign-in
needs `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY`, then `scripts/grant_admin.py <email>`. API docs: http://localhost:8000/docs

### Frontend

```bash
cd apps/web
npm install
echo NEXT_PUBLIC_API_URL=http://localhost:8000 > .env.local
npm run dev        # http://localhost:3000
```

## Tests

```bash
cd apps/api && .venv/Scripts/python -m pytest -q
cd apps/web && npm test && npm run typecheck && npm run lint && npm run build
```

Set `TEST_DATABASE_URL` to run the backend suite against PostgreSQL. Evidence:
[`docs/testing/sprint-1.md`](docs/testing/sprint-1.md) and
[`docs/sprint-5/acceptance-report.md`](docs/sprint-5/acceptance-report.md).

## Environment variables

See [`.env.example`](.env.example). Secrets live only in `apps/api/.env` locally and in
the Render dashboard; the frontend only receives the public `NEXT_PUBLIC_API_URL`.

## Abuse protection and operations

The public chat and WhatsApp are rate limited by the backend, with counters shared in the database.
Limits are set with `RATE_LIMIT_*` variables: see [`docs/sprint-5/rate-limiting.md`](docs/sprint-5/rate-limiting.md).
Backups are manual (`scripts/backup_database.py`): see
[`docs/sprint-5/production-readiness.md`](docs/sprint-5/production-readiness.md).

## Deployment

See [`docs/deployment/README.md`](docs/deployment/README.md).

## Customer memory

The assistant keeps short notes per customer (website browser or WhatsApp number), rewrites them as the
conversation develops and reads them in later chats. "Delete chat" on the website hides that browser's chats
from the customer and the assistant and removes its notes; staff keep the record, and test-drive requests
stay. Long numbers (phone, ID, card) are never stored in notes.
