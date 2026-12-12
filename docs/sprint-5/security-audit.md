# Security audit (2026-12-12)

## Fixed in Sprint 5

| Finding | Fix | Verified |
|---|---|---|
| No rate limit on the public chat | See [rate-limiting.md](rate-limiting.md) | Live |
| Large bodies were read before sign-in was checked | 413 limit in front of the app | Live |
| `/openapi.json` was public in production | Disabled in production | Live (404) |
| `/health` listed environment variable names | Removed | Live |
| No cache or transport headers on API replies | `no-store`, `nosniff`, HSTS | Live |
| Login limit reset on restart and was per instance | Shared counters | Automated |

## Checked, no change needed

| Area | Result |
|---|---|
| Admin API | 401 without a token or with a bad one (live). Roles are enforced by the backend (tests) |
| Database | Row Level Security on every table with no policies; the public key is refused on all tables (live, read-only) |
| Storage | The knowledge-base bucket is private |
| CORS | Only the website origin is allowed; a foreign origin is refused (live) |
| Webhook | Wrong verify token 403, unsigned or badly signed events 401 (live) |
| SQL injection | Queries use the ORM or bound parameters |
| XSS | Chat Markdown drops raw HTML; the only inline script is the fixed theme script |
| CSRF | Not applicable: the admin token travels in the `Authorization` header, not a cookie |
| Uploads | Type, size and file signature checks; PDF page and passage caps |
| SSRF | The backend requests only fixed provider addresses; vehicle image URLs must be Cloudinary |
| Dependencies | `pip-audit` and `npm audit --omit=dev`: no known vulnerabilities |
| Secrets | Local secret values are not in git history; only `.env.example` is tracked |
| Logs | No message text, phone numbers or tokens found in log statements |

## Remaining risks

- Supabase sign-ups are enabled. A new account gets no admin access, but you can turn sign-ups off in
  Supabase: Authentication, Sign In / Providers.
- The website's Content Security Policy allows inline scripts.
- PDF parsing runs inside the API process. Only signed-in staff can upload.
- There is no captcha. Someone with many IP addresses can use up the site-wide AI cap for the day,
  which blocks AI replies but costs nothing on the free tier.
- The GitHub repository is public. Never commit customer data, including files from `backups/`.
