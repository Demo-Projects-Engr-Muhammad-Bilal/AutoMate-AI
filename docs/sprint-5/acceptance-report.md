# Sprint 5 acceptance report (2026-12-12)

**Sprint 5 is not closed.** The live admin check and the live WhatsApp test are waiting for the owner.

| Phase | Implementation | Test evidence | Live | Action for you |
|---|---|---|---|---|
| 1 Chat protection | Done | Automated, incl. concurrency | Verified | None |
| 2 Gemini reliability | Done | Automated with simulated errors | Normal replies only | None |
| 3 WhatsApp end to end | Code covered by tests | Automated | **Not run** | Replace the expired token, then send test messages |
| 4 Admin and authentication | No code change needed so far | Automated | Refusals verified; signed-in screens **not checked** | Sign in to the admin in the Browser pane |
| 5 Security audit | Done | See security-audit.md | Verified where noted | Optionally disable Supabase sign-ups |
| 6 Production reliability | Done | Restart recovery automated; restore tested locally | Health and deploy verified | Run a first backup |
| 7 Regression | Done | Results below | Website chat verified | None |
| 8 Documentation | Done, apart from the pending live results | - | - | None |

## Test results

| Check | Result |
|---|---|
| Backend, SQLite | 214 passed, 11 skipped (PostgreSQL only) |
| Backend, PostgreSQL | 224 passed (run before one later counter test was added) |
| Web unit tests | 40 passed |
| TypeScript, ESLint, production build | Passed |
| `npm audit --omit=dev`, `pip-audit` | No known vulnerabilities |

Database change: one new table, `rate_limits`, applied to production. No existing data was changed.
Live smoke tests added a few conversations marked "QA test" to production.

Guides: [rate limiting](rate-limiting.md), [AI reliability](ai-reliability.md),
[security](security-audit.md), [WhatsApp](whatsapp-verification.md), [operations](production-readiness.md).
