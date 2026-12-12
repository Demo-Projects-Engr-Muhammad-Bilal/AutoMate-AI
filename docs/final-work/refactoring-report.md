# Refactoring report

Task 2, done on 2026-12-12 after Task 1 passed. Behaviour was to stay the same: no feature removed, no database change, the LangGraph workflow and the API schema unchanged.

## Audit findings and what was done

| Finding | Action |
|---|---|
| `api/routes/admin.py` held five unrelated areas and dashboard query logic | split into `routes/admin/` (auth, overview, vehicles, test_drives, documents); logic moved to `services/overview.py` and `services/knowledge.py` |
| Reply safety checks sat inside conversation handling | moved to `services/reply_guards.py` |
| Conversation ownership check and WhatsApp failure handling written twice | one function each |
| Unused constants, `Owner` alias, imports | removed |
| Five UI components and one formatter never imported | removed |
| `@types/three` listed as a runtime dependency | moved to development dependencies |
| `cn` imported from two places | application code uses `@/lib/utils` |
| Admin API client mixed session handling, types and endpoints; `Vehicle` repeated the public vehicle fields | `admin-session.ts`, `admin-types.ts`, `admin-api.ts`; `Vehicle` extends `PublicVehicle` |
| Filter tabs and search box copied between screens | `FilterTabs`, `SearchInput` |
| Chat window mixed conversation state and layout | `useChat` hook |
| Inbox thread panel held message and detail rendering | `thread-messages.tsx`, `thread-details.tsx` |

Not changed on purpose:

- React Context is used for the admin session and the theme only. No other state is shared widely enough to need it.
- `components/ui/sidebar.tsx` (723 lines) is generated shadcn code.
- `services/bookings.py` (about 300 lines) is one workflow and was written today.

## Architecture, before and after

The layers are the same: routes, services, models, and tools used by the LangGraph agent for both channels. What changed is where code lives: admin routes are a package, two services are new, and the web admin client and two large components are split.

| File | Lines before | After |
|---|---|---|
| `lib/admin-api.ts` | 347 | 88 |
| `features/chat/chat-window.tsx` | 361 | 236 |
| `features/admin/inbox/thread-panel.tsx` | 349 | 216 |
| `api/routes/admin.py` | 249 | five files, largest 80 |
| `services/conversation.py` | 215 | 175 |

The only visible difference: the vehicle status tabs gained a 1px overlap with their border, to match the other tab rows.

## Verification, with actual results

| Check | Before | After |
|---|---|---|
| Backend, SQLite | 187 passed, 10 skipped | 187 passed, 10 skipped (after groups 1 and 2) |
| Backend, PostgreSQL 16 + pgvector with all four migrations applied | 196 passed (before the last wording fix) | 197 passed |
| OpenAPI schema | recorded | identical after group 1 |
| Web unit tests | 37 passed | 40 passed (3 new tests for the admin list screens) |
| TypeScript, ESLint, production build | pass | pass |
| `npm audit` (runtime dependencies) | 0 vulnerabilities | 0 vulnerabilities |
| Secrets | | none of the local secret values appears in git history; pattern hits are placeholders and test values; only `.env.example` is tracked |

Local browser check on the built site with a mock model: car search, sending a chat message, and restoring the chat after a reload.

## Deployment verification

Commit `b0fb616`. Render reported the deployment successful.

- Health ok, database ok; 10 public listings.
- Six admin endpoints return 401 without a token, and 401 with a bad one.
- WhatsApp webhook: correct verify token 200 with the challenge, wrong token 403, unsigned and badly signed posts 401.
- Website chat: price answered from inventory, booking summary prepared, "maybe" saved nothing (4 rows before and after); history loads for its own session and returns 404 for another.
- Live site: car search works; `/admin/test-drives` redirects to sign-in.

WhatsApp outbound sending was checked by automated tests only. The signed-in admin screens were not opened on the live site.

## Remaining technical debt

1. The public chat endpoint has no rate limit, so anyone can use up the Gemini quota. This is the most important open item.
2. The login rate limiter is held in memory and keys partly on `X-Forwarded-For`, which a client can influence.
3. `/health` reports which integrations are configured. No secret values, but more than a public endpoint needs.
4. The content security policy allows inline scripts.
5. Python dependencies were not scanned for known vulnerabilities (`pip-audit` is not installed).
6. The GitHub repository is publicly readable. Confirm that is intended.
