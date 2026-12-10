# AutoMate AI

AI customer assistant for a car showroom. Customers chat on the website (and, from
Sprint 3, WhatsApp); both channels share one FastAPI backend, one LangGraph agent
powered by Google Gemini, and one Supabase PostgreSQL database.

Progress is tracked in [`index.html`](index.html). Project rules are in [`claude.md`](claude.md).

## Features (current state: Sprint 1)

- Website chat with loading, error and retry states, and conversation restore on reload
- FastAPI backend with validation, structured errors, CORS and a `/health` endpoint
- Conversations and messages stored in PostgreSQL
- Shared LangGraph agent with a Gemini service layer (rate-limit and outage handling)
- Offline mock LLM for local development and tests (refused in production)

Coming next: vehicle inventory tools, RAG over showroom PDFs, test-drive requests,
admin dashboard (Sprint 2); WhatsApp channel (Sprint 3).

## Stack

Next.js 16 · TypeScript · Tailwind CSS v4 · shadcn/ui · Python · FastAPI · LangGraph ·
Gemini API · Supabase PostgreSQL (+ pgvector) · Vercel · Render

## Repository layout

```text
apps/web/              Next.js website (chat UI)       -> Vercel
apps/api/              FastAPI backend + agent         -> Render
  app/api/routes/      HTTP endpoints
  app/agents/          LangGraph workflow and prompts
  app/services/        conversation + LLM services
  app/tools/           agent tool registry (Sprint 2)
  app/models/          SQLAlchemy models
  tests/               pytest suite
supabase/migrations/   SQL schema migrations
scripts/               migration runner, Gemini model checker
docs/                  architecture, decisions, testing, deployment
render.yaml            Render blueprint for the backend
```

## Local setup

Prerequisites: Python 3.12+, Node 20+, Docker (for a local PostgreSQL) or a Supabase project.

### Database

```bash
docker run -d --name automate-ai-postgres -e POSTGRES_PASSWORD=localdev -e POSTGRES_DB=automate \
  -p 127.0.0.1:54329:5432 pgvector/pgvector:pg16
docker exec -i automate-ai-postgres psql -U postgres -d automate < supabase/migrations/20261210000001_conversations.sql
```

### Backend

```bash
cd apps/api
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt     # .venv/bin/pip on macOS/Linux
cp ../../.env.example .env                             # then edit the backend values
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Use `LLM_PROVIDER=mock` to run without a Gemini key. API docs: http://localhost:8000/docs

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
[`docs/testing/sprint-1.md`](docs/testing/sprint-1.md).

## Environment variables

See [`.env.example`](.env.example). Secrets live only in `apps/api/.env` locally and in
the Render dashboard; the frontend only receives the public `NEXT_PUBLIC_API_URL`.

## Deployment

See [`docs/deployment/README.md`](docs/deployment/README.md).
