# System architecture

## Requirements summary

AutoMate AI is a customer assistant for one car showroom. Customers talk to it on the
website and (Sprint 3) on WhatsApp. Both channels share one backend, one LangGraph
agent, one database and one knowledge base. Full requirements live in `CLAUDE.md`.

### User stories (Sprint 1)

| As a… | I want to… | So that… | Status |
|---|---|---|---|
| Customer | open the website and chat with an assistant | I get answers without waiting for staff | Done |
| Customer | see that the assistant is replying, and a clear message when it fails | I know whether to wait or retry | Done |
| Customer | come back to the page and see my conversation | I don't have to repeat myself | Done |
| Customer | be told plainly when the assistant can't look something up | I'm never given invented prices or stock | Prompt rule in place; tools arrive in Sprint 2 |
| Showroom | have every message stored | conversations can be reviewed later (admin UI in Sprint 2) | Done |

### Acceptance criteria used for Sprint 1

- `POST /api/chat` creates or continues a conversation, stores the customer message and the reply, and returns the reply.
- History is read from the database on every turn (not kept in server memory, which Render's free tier would lose).
- A failed AI call returns a friendly error, keeps the customer's message, stores no fake reply, and returns the conversation id so a retry continues the same conversation.
- A conversation can only be continued or read with the browser session id that created it.
- `GET /health` reports database reachability and whether the LLM is configured.

## Components

```text
apps/web  (Next.js 16, TypeScript, Tailwind v4, shadcn/ui)       -> Vercel Hobby
   │  POST /api/chat, GET /api/conversations/{id}  (JSON, CORS-restricted)
   ▼
apps/api  (FastAPI)                                               -> Render Free
   ├─ api/routes        HTTP layer: validation, status codes only
   ├─ services/conversation.py   channel-agnostic: persist -> agent -> persist
   ├─ agents/graph.py   LangGraph: START -> prepare -> respond -> END
   ├─ services/llm.py   LLMClient protocol; GeminiClient (google-genai) | MockLLMClient
   ├─ tools/            tool registry (Sprint 2: inventory, RAG, test drive)
   ├─ models/           SQLAlchemy models (conversations, messages)
   └─ core/             settings, structured errors
   ▼
Supabase PostgreSQL (+ pgvector in Sprint 2)   schema: supabase/migrations/*.sql
```

The WhatsApp webhook (Sprint 3) will call the same `handle_customer_message(...)`
with `channel="whatsapp"` and `customer_ref=<wa_id>`. Nothing in the agent is
website-specific.

## Request flow (website)

1. The browser keeps a random anonymous `session_id` and the current `conversation_id` in `localStorage`.
2. `POST /api/chat {message, session_id, conversation_id?}`.
3. The service checks the conversation belongs to this channel and session, stores the user message and commits.
4. The last `MAX_HISTORY_MESSAGES` turns are loaded from the database and passed to the agent.
5. The agent's `prepare` node trims history so it starts with a user turn; `respond` calls the LLM with the system prompt.
6. The reply is stored with `metadata.provider` and returned.

## Data model (Sprint 1)

| Table | Key columns | Notes |
|---|---|---|
| `conversations` | `id uuid`, `channel` (`website`/`whatsapp`), `customer_ref`, `status` (`active`/`handover`/`closed`), timestamps | `customer_ref` is the browser session id or, later, the WhatsApp `wa_id` |
| `messages` | `id uuid`, `conversation_id` FK (cascade), `role` (`user`=inbound, `assistant`=outbound), `content`, `metadata jsonb`, `created_at` | indexed on `(conversation_id, created_at)` |

Row Level Security is enabled on both tables with no policies, so Supabase's public
anon key cannot touch them. The backend connects as the database owner.

## Error contract

Every error is `{"error": {"code", "message", ...}}`. Codes used so far:
`validation_error` (422), `not_found` (404), `ai_rate_limited` (429),
`ai_unavailable` (503), `internal_error` (500). Stack traces are never returned.
