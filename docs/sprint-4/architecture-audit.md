# Sprint 4: architecture audit, baseline and implementation plan

Date: 2026-12-11. Scope source: the owner's Sprint 4 kickoff brief (unified human handover, admin
redesign, authentication hardening, refactoring, React Context). Sprint 3 tasks 5 to 9 stay open
under Sprint 3 and are not part of this sprint.

## 1. Baseline (measured before any Sprint 4 change)

| Item | Result |
|---|---|
| Repository | `main`, monorepo: `apps/api` (FastAPI, about 2.7k lines), `apps/web` (Next.js 16, React 19, Tailwind 4, base-ui shadcn), `supabase/migrations` (3), `docs`, `scripts` |
| Backend tests | 121 passed (pytest on SQLite, external services mocked) |
| Frontend tests | 30 passed (vitest); `tsc`, ESLint and `next build` clean |
| Live API | `/health` ok: database, Gemini, Cloudinary and WhatsApp send/receive configured |
| Live WhatsApp | 23 inbound messages processed, 38 outbound replies marked read (database counts) |
| Tracker | Sprint 1 9/9, Sprint 2 11/11, Sprint 3 4/9, Sprint 4 0/14 |

## 2. Architecture as built

Customer (website or WhatsApp) -> `handle_customer_message` -> LangGraph agent (Gemini) -> tools ->
Supabase Postgres. Website: `POST /api/chat`. WhatsApp: signed webhook -> background
`process_inbound` -> the same function. Admin: Next.js pages call `/api/admin/*` with a Supabase JWT
(verified against the JWKS, then looked up in `admin_users`).

## 3. Findings relevant to Sprint 4

### 3.1 Human handover (highest priority)

| # | Finding | Evidence |
|---|---|---|
| H1 | **The AI keeps answering after handover.** `handle_customer_message` never looks at `conversation.status`. A flagged conversation is only a label. | Live WhatsApp conversation in status `handover` has the AI answering after the flag (18 messages) |
| H2 | **Admins cannot reply.** There is no endpoint or UI to send a message as a human on either channel. | `admin.py` has only list, read and status PATCH |
| H3 | **No ownership.** No claim, assignment or release; two admins could work the same conversation. | `conversations` has no assignee columns |
| H4 | **Website customers cannot receive a human reply.** The chat only shows the response to its own POST; there is no way to pick up later messages. | `chat-window.tsx` fetches history once on load |
| H5 | Resolve and resume-AI are one PATCH status with no history of who did what. | `set_conversation_status` |
| H6 | The inbox is a plain list: no search, no "needs a human" queue, no assignee filter; the list runs a query per row for the last message. | `admin_list_conversations` |
| H7 | WhatsApp delivery status exists per AI reply but a human reply would need the same record, and WhatsApp's 24 hour window means a human reply can legitimately fail. | `whatsapp_messages` rows, error 131047 |
| H8 | AI/human race: an AI reply started before an admin claimed the conversation would be saved afterwards. | no re-check before saving the reply |

### 3.2 Authentication and authorization

| # | Finding |
|---|---|
| A1 | Every admin route requires a valid JWT plus an `admin_users` row: good. But there are no roles, so every admin can do everything. |
| A2 | Tokens are kept in `sessionStorage` (readable by script on the page). Logout only clears the local copy; the Supabase session is not revoked. |
| A3 | Route protection is client-side only (the page shell redirects). The backend is the real gate, which is correct, but the shell flashes content states. |
| A4 | Login throttling is in memory (resets on restart). |
| A5 | No password recovery. |
| A6 | No security headers (CSP, frame, referrer) on the web app. |
| A7 | No service-role key is used or exposed anywhere (checked: only the publishable key is configured). |

### 3.3 UI/UX

| # | Finding |
|---|---|
| U1 | Admin pages hardcode stone/amber colours; there are no theme tokens in use, so no dark mode. |
| U2 | Top-bar navigation wraps badly on tablet and mobile; no sidebar. |
| U3 | Loading, empty and error states exist but are inconsistent between pages. |
| U4 | `components.json` is configured (base-nova, neutral) but only five shadcn components are installed. |

### 3.4 Code structure

| # | Finding |
|---|---|
| C1 | `admin.py` builds response objects inline (conversation summary is built in three places); conversation logic lives partly in routes. |
| C2 | Frontend: session handling is a module-level store plus a hook in the shell; no shared auth or theme state. |
| C3 | Tests run on SQLite; production is Postgres (JSONB, pgvector). Postgres-only behaviour is checked by live scripts. |

## 4. Design decisions

1. **Conversation status** gains `human` (an admin has claimed it). Full set: `active` (AI answers),
   `handover` (waiting for a human, AI paused), `human` (claimed, AI paused), `closed` (resolved).
   AI answers only when status is `active`. A customer message on a `closed` website conversation
   reopens it as `active`; WhatsApp already starts a new conversation after a close.
2. **Ownership**: `assigned_to` (admin user id) and `assigned_at` on `conversations`. Claim is
   rejected with 409 if another admin holds it, unless that admin released it or the caller is an
   owner/admin taking over.
3. **Human messages** are stored as `role = assistant` with `meta.sender = "human"` and the admin's
   email, so the existing schema, history for the model and customer display keep working. A
   `client_message_id` in the request makes sends idempotent (a retry never sends twice).
4. **Delivery**: website messages are delivered when stored (customer polls); WhatsApp messages go
   through the existing Graph client and `whatsapp_messages` records, with the failure reason kept
   and a retry action.
5. **Customer side of the website**: the chat polls the conversation (every 5 s, only while a
   handover is pending or active) and shows human messages with a "Showroom team" label.
6. **AI/human conflict**: the status is re-read before saving an AI reply; if an admin claimed the
   conversation while the AI was thinking, the AI reply is discarded and never sent.
7. **Roles**: `owner`, `admin`, `agent` on `admin_users` (existing admin becomes `owner`).
   Agents handle conversations and test drives; vehicles, documents and the team list need `admin`.
8. **Theme**: install the supplied Tweakcn Claude theme with the shadcn CLI (pnpm dlx), use its
   OKLCH tokens everywhere in admin, light and dark, class-based, stored in `localStorage`.
9. **Context**: `AuthProvider` (session, role, sign in/out) and `ThemeProvider` (theme). No other
   global state; server data stays in hooks.

## 5. Implementation sequence

| Phase | Work | Depends on | Main risks |
|---|---|---|---|
| 1 | Audit, baseline, this plan | none | none |
| 2 | Migration + backend handover (claim, assign, release, reply, resolve, resume, retry), AI pause, customer polling endpoint, tests | 1 | live database change (additive migration only; no data deleted); WhatsApp reply failing outside the 24 hour window |
| 3 | Roles and auth hardening (role checks, logout revocation, password recovery endpoints, security headers) | 2 | recovery needs a redirect URL set in the owner's Supabase dashboard (an owner step) |
| 4 | Theme install, `ThemeProvider`, `AuthProvider`, sidebar shell, shadcn components | 1 | the CLI rewrites `globals.css`/`components.json`: reviewed and tested before keeping |
| 5 | Unified inbox UI (list, filters, thread, composer, claim/assign/resolve/resume, delivery states) and website chat polling | 2, 4 | polling load on Render free |
| 6 | Redesign remaining admin pages with tokens and shared states; responsive checks | 4 | regressions in forms: covered by existing tests |
| 7 | Refactor (shared serializers, remove duplication, types), regression and live verification, docs, tracker | 2 to 6 | none new |

Deployment: the migration is applied to the live database by the existing script, after local
tests pass. Anything needing the owner (Supabase redirect URL, creating extra admin accounts) is
documented, not guessed. WhatsApp live verification of human replies needs a real message from
the owner's number after the Meta subscription is working.
