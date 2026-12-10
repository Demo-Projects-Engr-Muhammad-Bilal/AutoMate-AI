# Deployment guide (Sprint 1)

Status (2026-12-10):
- Backend: **live** on Render at https://automate-ai-api.onrender.com (verified below).
- Frontend: not yet deployed to Vercel.

## 1. Supabase (database)

1. Create a free Supabase project.
2. Run `supabase/migrations/*.sql` in order, either in the SQL editor or with
   `DATABASE_URL=... apps/api/.venv/Scripts/python scripts/apply_migrations.py`.
3. Copy the **Session pooler** connection string (IPv4-compatible, works from Render).

## 2. Gemini

1. Create an API key in Google AI Studio.
2. `GEMINI_API_KEY=... apps/api/.venv/Scripts/python scripts/list_gemini_models.py --ping`
   to confirm the model id in `GEMINI_MODEL` exists and answers.

## 3. Backend on Render (free)

1. Push the repo to GitHub, then in Render choose **New > Blueprint** and select it;
   `render.yaml` defines the service (`rootDir: apps/api`, health check `/health`).
2. Enter `DATABASE_URL`, `GEMINI_API_KEY` and `CORS_ORIGINS` (the Vercel URL).
3. Check `https://<service>.onrender.com/health` returns `"database": "ok"` and
   `"llm_configured": true`.

Pitfall seen on the first deploy: a trailing space pasted into `DATABASE_URL` made Supabase
reject the database name (`database "postgres " does not exist`). Settings now strip
whitespace from every variable. If `/health` returns 503, the Render log line
`Database check failed: ...` names the cause without showing the password.

Free-tier notes: the service sleeps after inactivity, so the first request can take
30-60 seconds; the frontend waits up to 45 seconds and shows a retry button. No data is
kept on Render's disk.

## 4. Frontend on Vercel (Hobby)

1. Import the GitHub repo, set **Root Directory** to `apps/web` (framework: Next.js).
2. Set `NEXT_PUBLIC_API_URL=https://<service>.onrender.com`.
3. Deploy, then add the Vercel URL to Render's `CORS_ORIGINS`.
