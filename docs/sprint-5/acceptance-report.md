# Sprint 5 acceptance report (2026-12-12)

**Sprint 5 is not closed.** One item is left: the password reset flow has not been tried on the live site.

| Phase | Implementation | Test evidence | Live | Action for you |
|---|---|---|---|---|
| 1 Chat protection | Done | Automated, incl. concurrency | Verified | None |
| 2 Gemini reliability | Done | Automated with simulated errors | Normal replies only | None |
| 3 WhatsApp end to end | Done | Automated | **Passed**, see whatsapp-verification.md | Make sure the new token does not expire |
| 4 Admin and authentication | Account menu crash found and fixed | Automated | Sign-in, screens, sign-out and redirect of signed-out visitors checked; password reset **not checked** | Try "Forgot your password?" |
| 5 Security audit | Done | See security-audit.md | Verified where noted | Optionally disable Supabase sign-ups |
| 6 Production reliability | Done | Restart recovery automated; restore tested locally | Health and deploy verified | Run a first backup |
| 7 Regression | Done | Results below | Website chat verified | None |
| 8 Documentation | Done, apart from the password reset result | - | - | None |

## Test results

| Check | Result |
|---|---|
| Backend, SQLite | 214 passed, 11 skipped (PostgreSQL only) |
| Backend, PostgreSQL | 224 passed (run before one later counter test was added) |
| Web unit tests | 41 passed |
| TypeScript, ESLint, production build | Passed |
| `npm audit --omit=dev`, `pip-audit` | No known vulnerabilities |

Database change: one new table, `rate_limits`, applied to production. No existing data was changed.
Live smoke tests added a few conversations marked "QA test" to production.

## Found during live checks

- Opening the admin account menu crashed the page, so staff could not sign out. Fixed, with a test.
- At the owner's request: themed scrollbars, pointer and hover cues, centred sign-in text, and a
  "Signing in…" button label.

Guides: [rate limiting](rate-limiting.md), [AI reliability](ai-reliability.md),
[security](security-audit.md), [WhatsApp](whatsapp-verification.md), [operations](production-readiness.md).
