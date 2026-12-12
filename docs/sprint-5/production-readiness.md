# Production readiness

| Area | State |
|---|---|
| Health check | Render uses `/health`, which also checks the database |
| Startup | No migrations run at start; apply them with `scripts/apply_migrations.py` before deploying |
| Database connections | Small pool with pre-ping, 10 s connect and pool timeouts, recycled every 10 minutes |
| Cold starts | Render Free sleeps when idle; the first request can take about a minute |
| Background work | WhatsApp replies run in the web process. Interrupted messages get an apology at the next start; they are not retried |
| Failed WhatsApp sends | Recorded; the admin inbox can retry staff replies |
| Deployment | Render and Vercel deploy from `main` |

## Backups and recovery

- Supabase's [backup documentation](https://supabase.com/docs/guides/platform/backups) lists automatic
  daily backups for Pro, Team and Enterprise projects, and tells free projects to export their own data.
- A free project is [paused after 7 days of low activity](https://supabase.com/docs/guides/platform/free-project-pausing)
  and is resumed from the dashboard.
- `scripts/backup_database.py` exports the application tables and restores them into an empty database.
  Backup and restore were tested on a local PostgreSQL with sample rows.
- **No backup of the production data has been taken, and none is scheduled.** To take one:

  ```powershell
  apps\api\.venv\Scripts\python.exe scripts\backup_database.py backup
  ```

- Not covered by the script: uploaded PDFs, vehicle photos and admin sign-in accounts.

## Monitoring

There is no error tracking service, uptime monitor or alert. What exists: `/health`, the Render log
(warnings and errors for rate limits, Gemini failures, WhatsApp failures and recovery) and the failed
delivery markers in the admin inbox. A free uptime monitor on `/health` would be a sensible next step.
