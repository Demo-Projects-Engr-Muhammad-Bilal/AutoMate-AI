# ADR 0002: Sprint 2 technical decisions

Date: 2026-12-11. Status: accepted.

1. **Tool-calling loop in LangGraph** (`prepare -> agent <-> tools -> END`, at most
   `MAX_TOOL_ROUNDS`). The LLM only chooses tools and arguments; every vehicle, document,
   test-drive and handover fact comes from backend code. Tool failures are returned to the
   model as `{"ok": false, "error": ...}` so it cannot report a failed action as done.
2. **Tools get the conversation from the backend** (`ToolContext`), never from model
   arguments, so a request or handover always lands on the conversation that asked for it.
3. **Vehicle ids are remembered in message metadata** and shown back to the model as an
   internal `[reference: ...]` note, so "book the second one" works without guessing ids.
   The note is stripped from replies and never stored in customer-visible text.
4. **Admin auth through the backend.** Login and refresh are proxied to Supabase Auth with
   the public publishable key; the backend verifies Supabase JWTs locally (JWKS, ES256,
   audience and issuer checked) and then requires the user in `admin_users`. The browser
   keeps the session in `sessionStorage`. No service-role key exists anywhere in the system.
5. **Storage with the admin's own token.** PDFs go to the private `knowledge-base` bucket;
   Storage RLS allows only `public.is_admin()`, enforced by Supabase itself.
6. **Embeddings: `gemini-embedding-001` at 768 dimensions, re-normalised.** Checked live:
   `gemini-embedding-2` merges a list of inputs into one vector, so it does not suit batch
   chunk embedding. pgvector HNSW cosine index.
7. **Background processing with FastAPI BackgroundTasks.** Render free has no worker; the
   document status (`uploaded -> processing -> ready | failed`) and a reprocess endpoint
   cover restarts mid-processing.
8. **No seeded inventory or documents.** Real data is entered by the showroom through the
   dashboard; live checks use records tagged as test data and delete them afterwards.
9. **Test drives are requests.** The agent can only create `new` requests; staff change the
   status. Dates are validated in `SHOWROOM_TIMEZONE` (default Asia/Karachi), up to 90 days ahead.
10. **Vehicle images on Cloudinary, uploaded by the backend** (owner's request). The browser sends
    the file to `POST /api/admin/vehicles/images` (admin only, JPEG/PNG/WebP by magic bytes, 5 MB);
    the backend makes a signed upload, so the API secret never reaches the browser, and returns
    the `secure_url`. Vehicle records accept only `https://res.cloudinary.com` image URLs.
