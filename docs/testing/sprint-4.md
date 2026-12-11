# Sprint 4 testing record

Everything below was run on 2026-12-12 against commit `51ea1bb` unless stated. Mocked and live checks are kept apart on purpose.

## Automated results

| Suite | Command | Result |
|---|---|---|
| Backend (SQLite, mocked LLM and WhatsApp sender) | `pytest -q` in `apps/api` | 135 passed |
| Frontend unit and component tests | `npx vitest run` in `apps/web` | 37 passed (7 files) |
| TypeScript | `npx tsc --noEmit` | clean |
| ESLint | `npx eslint src` | clean |
| Production build | `npx next build` | succeeds, 10 routes |

Baseline before Sprint 4 was 121 backend and 30 frontend tests.

### What the new tests cover

- `tests/test_handover.py` (11): AI stays silent after handover; claim, human reply and customer visibility with no admin email leaked; resolve, resume and reopen by a new customer message; an AI reply that races a claim is discarded; 409 and 403 ownership rules and takeover; assign and release; role gating; idempotent replies; WhatsApp human reply sent as typed; WhatsApp failure and retry; inbox filters.
- `tests/test_admin_auth.py` (+3): backend logout revokes the Supabase session; forgot-password gives identical answers for known and unknown emails; reset-password refuses an invalid token without calling Supabase and enforces password length.
- `inbox.test.tsx` (6): claim then reply with an idempotency id; composer locked while another admin holds the conversation; a failed send reuses the same id so the customer cannot get it twice; failed delivery shows its reason and "Send again"; list shows both channels, waiting dot and assignee; loading and empty states.
- `chat-window.test.tsx` (+1): the customer chat polls while a person is handling it and shows the human reply.

These are mocked tests: no real Gemini, Supabase Auth or WhatsApp call is made by them.

## Manual browser verification (local demo server)

A local demo API with SQLite, a mock LLM and a test JWT key, plus the Next dev server, were driven in the in-app browser. Test tokens were throwaway local keys.

- Inbox in light and dark theme, desktop 1280x800: queue, thread, claim, assign dropdown, resolve, resume AI.
- Claim moved a conversation from "Needs a person" to "With a person" and recorded the event.
- A reply showed as sent, then as "Not delivered: Sending is not configured" with "Send again" (the demo has no sender, so this is the expected result).
- Mobile 375x812: list and thread switch with a back button; an overflow of the filter row was found and fixed.
- Overview and test-drive pages render with the theme tokens.

Not verified in a browser: tablet width, the vehicles and knowledge-base pages with real data, the password-reset pages against real Supabase email.

## Live checks

See the Sprint 4 section of the final report for deployment state. The database migration `20261213000001_handover.sql` was applied to the live Supabase project and checked (new columns, `conversation_events`, existing admin has role `owner`).

## Known limitations

- WhatsApp only allows free-form replies within 24 hours of the customer's last message (Meta error 131047); the dashboard shows the failure and lets the admin resend.
- While a person handles a WhatsApp conversation the customer gets no automatic reply to non-text messages.
- The inbox polls every 4 to 8 seconds; on Render free this is fine for one showroom but is not a websocket.
- Password recovery needs `https://web-psi-brown-20.vercel.app/admin/reset-password` added to Supabase Auth redirect URLs, and email delivery set up in Supabase.
- The login rate limiter is in memory, so it resets when the free instance restarts.
