# Sprint 2 test evidence

Run on 2026-12-11, Windows 11, Python 3.14, Node 24.

## Automated tests (offline: SQLite, mock LLM, mock embeddings, fake Storage)

| Suite | Command | Result |
|---|---|---|
| Backend | `cd apps/api && .venv/Scripts/python -m pytest -q` | 79 passed |
| Frontend | `cd apps/web && npm test` | 20 passed |
| Frontend typecheck / lint / build | `npm run typecheck`, `npm run lint`, `npm run build` | clean, build succeeded |

What the new backend tests cover:

- **Inventory** (`test_inventory.py`): admin create/update/deactivate, validation (negative price,
  bad year, unknown enum, unsafe image URL), public list hides inactive and sold cars, filters
  (budget, make, transmission, year, availability), free-text search, and every agent tool
  returning database values or an explicit error (unknown id, bad arguments, empty results).
- **Test drives** (`test_test_drives.py`): past / too-far / already-passed slots, phone and time
  parsing, request saved as `new` with "NOT a confirmed booking", duplicate tool calls return
  the same request, sold or deactivated cars refused, admin list and status changes.
- **Knowledge base** (`test_knowledge.py`): PDF-only, size and magic-byte checks, duplicate
  upload (SHA-256) rejected, unreadable PDF marked `failed`, reprocess, delete removes the
  stored file, chunking/overlap/cleaning, retrieval returns the relevant passage and nothing
  for unrelated questions, chat answers a policy question through RAG.
- **Admin auth** (`test_admin_auth.py`): every admin route returns 401 without a token; expired,
  wrong-audience, wrong-issuer and forged-signature tokens rejected (real ES256 verification
  with a local key); signed-in non-admins get 403; login proxy only returns tokens to admins;
  login rate limit (5 attempts / 5 minutes).
- **Agent and handover** (`test_agent_tools.py`): tool loop feeds results back, tool rounds are
  capped, vehicle ids from earlier replies are given back to the model but never shown to the
  customer, asking for a human flags the conversation and it appears in the admin queue,
  admins can mark it handled or close it, channel filters.

**Mocked vs real:** these suites never call Gemini, Supabase Auth or Supabase Storage.

## Live checks (real Supabase PostgreSQL + pgvector and real Gemini)

- Migration `20261211000001_showroom.sql` applied to the Supabase project with
  `scripts/apply_migrations.py` (pgvector 0.8.2, HNSW index, private `knowledge-base` bucket,
  Storage RLS limited to `public.is_admin()`).
- `scripts/verify_sprint2_live.py` created two vehicles and one policy PDF clearly marked as
  test data, ran 10 customer messages through `handle_customer_message` (the shared agent
  path), then deleted everything. Results with `gemini-3.5-flash` + `gemini-embedding-001`:

| Check | Result |
|---|---|
| "Do you have any Testmake cars? What are the prices?" | `search_cars`; both cars with exact database prices and availability |
| Compare the two | `compare_cars`; table matches the database (price, year, mileage, engine, seats) |
| "Is the Beta available?" | `check_availability`; "reserved" |
| "Do you have a Lamborghini Aventador?" | `search_cars`; "not in stock", nothing invented |
| Test drive with name, number, "tomorrow at 3pm" | one request saved: correct car, `+`-less normalised number, 2026-12-12 15:00, status `new`; reply says it is a request, not a confirmed booking. The model called the tool twice; the second call was deduplicated |
| "What warranty comes with a used Testmake car?" | `search_knowledge_base`; answer quotes the document and names it |
| "Do you offer free car washes for life?" | `search_knowledge_base`; "no information", offers a human |
| "Can I speak to a real person about financing?" | `request_human_handover`; conversation status `handover` with a reason |
| Document indexing | 2 pages, 2 chunks, status `ready` |

  Observed similarity: relevant query 0.72, unrelated query 0.59. `RAG_MIN_SIMILARITY` is set
  to 0.62 so unrelated passages are not handed to the model.
- One fix came out of the live run: "Testmake Alpha" also returned the Beta (only the make
  matched), so free-text search now keeps only the best-matching cars (regression test added).
- Gemini free tier returned 429/503/504 under rapid back-to-back calls; the client's retry and
  fallback handled it, and the live script paces requests.
- Admin auth against the real project: Supabase JWKS reachable (ES256); a wrong password is
  rejected by Supabase Auth and reported as "Invalid email or password."; missing and forged
  tokens get 401. Admin rights were granted to the owner's account with `scripts/grant_admin.py`.

## Pending live verification

Signing in as the real admin and uploading a real PDF on the deployed site needs the owner's
password, which is never shared with the assistant. See the tracker notes for the result.

## Live verification by the owner (2026-12-11)

- Render initially had no Supabase variables in the running service (`/health` now lists
  the names it sees, never values); after the owner added them, live sign-in reached Supabase.
- The owner signed in at `/admin` with the granted admin account and uploaded a 21-page
  text PDF (a sample showroom guide). It reached `ready` with 62 chunks, and the file is in the
  private `knowledge-base` bucket. This exercised real JWT verification, the `admin_users`
  check, Storage RLS (`public.is_admin()`) and background processing on Render.
- Live chat API against that document: opening hours, used-car warranty and financing
  documents were answered from `search_knowledge_base` and named the document. With no
  vehicles entered, "which cars do you have and what do they cost?" called `search_cars`
  and said nothing matching is in stock, so the prices printed in the PDF were not quoted.
- Replacing a document: deleting a `knowledge_documents` row removes all its chunks
  (62 to 0, checked in a rolled-back transaction on the live database), and the admin delete
  endpoint also removes the stored file (automated test).
- Not yet exercised live: the Vehicles, Test drives and Conversations admin screens
  (tracker tasks s2t9 and s2t10 stay open until they are).

## Cloudinary vehicle images (2026-12-11)

- Automated: admin-only upload route, JPEG/PNG/WebP detected by content (SVG/PDF/empty/oversize
  rejected), signature matches Cloudinary's documented algorithm, secret never in the request,
  credential errors mapped, vehicles accept only `https://res.cloudinary.com` URLs; frontend
  uploader uploads, rejects unsupported files and removes images.
- Live: a signed upload with the owner's real credentials stored a generated 8x8 PNG under
  `automate-ai/vehicles`, the public URL served it (200 image/png), and it was then deleted
  (`destroy` returned ok). Render reports `image_uploads_configured: true`; the live upload
  route returns 401 without an admin token.

## Demo inventory loaded (2026-12-11)

- `scripts/seed_demo_vehicles.py` loaded the 10 cars from the local car dataset (not committed).
  The dataset only identifies make/model/body/colour; year, price, transmission, fuel,
  condition, availability and mileage are owner-approved demo values, and every description
  says "Demo listing".
- Verified: 10 active vehicles in Supabase, 5 Cloudinary images each (50), every image URL
  returns 200 and is byte-identical to its source file, make/model match each `car.txt`,
  the live public `/api/vehicles` returns all 10, and live chat answered an SUV-under-budget
  question with the two matching cars and their exact database prices.

## Chat formatting and in-chat vehicle photos (2026-12-11, live)

- Cause of "View Photo 1..5" links: the reply was saved at 13:39 UTC, before the gallery fix
  was deployed; old replies kept their links, which the new Markdown renderer showed as links.
  Older replies with photo links are now turned into a gallery when read (stored rows unchanged).
- Live (https://web-psi-brown-20.vercel.app), real browser: "Can u provide me images of this car?"
  after a Corolla search showed 5 Corolla thumbnails inside the chat; clicking opened the in-page
  viewer; the Alto request showed the black Alto's 5 photos; after reload all 10 thumbnails were
  present and loaded, with no Cloudinary URLs in the chat text. Screenshots in `screenshots/`.
- The owner's earlier conversation now returns its Corolla gallery from the live API with no links
  left in the text.
- Corolla year: the dataset says 2017-2020 (visual estimate); 2019 is a demo value. Every demo
  listing now states the estimated range and the agent is given that note in search results.
