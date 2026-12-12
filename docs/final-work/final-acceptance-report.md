# Final acceptance report

## Task 1: AI sales consultant and test-drive booking

Status: acceptance criteria met on 2026-12-12, with the limits listed below.

### Requirements and evidence

| Requirement | Evidence | Result |
|---|---|---|
| Preparing a summary never creates a record | unit tests; live run (0 rows after the summary) | pass |
| Explicit yes in a separate message; "maybe", "let me think", "okay, tell me more" create nothing | tests for 11 refusals; live "maybe" left 0 rows; transcript 07 | pass |
| Confirmation bound to exact details; changes need a new summary | tests for changed time, changed car, moved-on conversation; transcripts 07, 08 | pass |
| No duplicates from repeats, webhook retries, simultaneous requests | parity and webhook tests; 8 parallel confirmations on PostgreSQL saved one row; live second "yes" added no row | pass |
| Ownership checked for change and cancel | tests on both channels | pass |
| Real TD- reference and saved details | summaries and results are written by the backend; invented references are replaced | pass |
| Opening hours not promised | fixed wording in every summary | pass |
| Live booking with labelled test data, verified in Supabase, then cancelled | see below | pass |
| Real Gemini journeys kept apart from mocks, failures recorded | `transcripts/` | pass |
| Website and WhatsApp parity | `test_booking_parity.py` through the signed webhook; transcript 11 | pass in tests; no live WhatsApp message was sent |

### Tests

- Backend on PostgreSQL 16 with pgvector (local, Supabase objects stubbed): 196 passed.
- Backend on SQLite after the last wording fix: 187 passed, 10 skipped (the PostgreSQL-only concurrency tests).
- Frontend: TypeScript, ESLint and 37 unit tests passed.

These use a scripted or mock model, not Gemini.

### Real Gemini transcripts

`transcripts/` holds run 3: all 11 journeys, every reply from `gemini-3.5-flash-lite` (the primary model's free-tier quota was used up by the earlier runs). `run-1-before-strict-gate/` and `run-2-defects-found/` are kept with their defects.

Still imperfect in run 3:

- 09 (and once in 07) says the team will be in touch "shortly", a timing promise the instructions forbid.
- 02 quotes prices without saying the listing is a demo.

### Live verification (production API and Supabase)

Chat session labelled as a QA test, customer "QA Test Do Not Call", phone 03000000000, Toyota Yaris, 20 December 2026 16:00.

| Message | Rows for this chat in `test_drive_requests` |
|---|---|
| request with all details | 0 |
| "maybe" | 0 |
| "okay, I want to book it" | 0 |
| "yes" | 1, status `new`, reference TD-08ABF96D |
| "yes" again | 1 |
| "please cancel that test drive" | 1, status `new` |
| "yes cancel" | 1, status `cancelled` |

The cancelled test record (id `08abf96d-212f-462b-86f4-e5aec81f2b97`) was left in place with the note "Cancelled by the customer in chat". The other three rows in the table existed before and were not touched. Nobody was contacted: the website channel sends no messages.

The second "yes" was answered "already booked". That wording was then blocked: an unconfirmed request is now described as received and not confirmed (covered by a test; deployed after the live run).

### Not verified

- A live WhatsApp booking (it needs a message from a real phone that agrees to take part).
- The reference on the signed-in admin screen (needs the owner's sign-in).
- Behaviour under Gemini quota exhaustion beyond the existing retry and fallback.

## Task 2: refactoring

Status: complete. Details, before and after, and figures are in `refactoring-report.md`.

**What and why:** admin routes, reply safeguards, the web admin client and two large components were split so each file has one job; duplicated UI and unused code were removed. No feature, API schema or database change.

**Tests after refactoring:** backend 197 passed on PostgreSQL with all migrations applied; web 40 passed; TypeScript, ESLint and the production build passed.

**Deployment (commit `b0fb616`):** live health, inventory, admin protection, WhatsApp webhook checks, chat, history and a booking summary were verified. No new test-drive record was created by these checks. The full booking with save and cancel was verified live before the refactor; the booking service was not changed by it, and the booking tests pass on the deployed code.

**Remaining technical debt:** listed in `refactoring-report.md`. The first item, no rate limit on the public chat, should be done next.

**Other documents:** `ai-sales-agent.md` (behaviour), `booking-workflow.md` (booking rules and limits), `transcripts/` (real Gemini runs).
