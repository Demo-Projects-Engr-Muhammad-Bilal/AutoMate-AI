# Sprint 2 completion report: Showroom Intelligence & Admin Dashboard

Date: 2026-12-11. Status: **complete**. All 11 Sprint 2 tasks are ticked in `index.html` after the
checks below. Sprint 3 has not been started and waits for the owner's approval.

Live system: website https://web-psi-brown-20.vercel.app, API https://automate-ai-api.onrender.com
(Render free tier), Supabase Postgres + pgvector, Gemini, Cloudinary for vehicle photos.

## Tasks

| # | Task | How it was verified |
|---|------|---------------------|
| s2t1 | Vehicle database | Migration applied to Supabase; constraints and indexes in place; 10 vehicles stored |
| s2t2 | Vehicle inventory APIs | Create, update, deactivate, list, search, filter and availability endpoints covered by tests; admin-only writes return 401/403 without a valid admin token |
| s2t3 | AI vehicle search and filtering | Live chat answered budget and body-type questions with only the matching cars and their exact database prices |
| s2t4 | Vehicle details and comparison | Agent tools `get_car_details`, `compare_cars`, `check_availability` tested offline and live |
| s2t5 | PDF upload and processing | Owner uploaded the showroom guide live: 21 pages → 62 chunks, status `ready`, file in the private bucket |
| s2t6 | RAG (Gemini embeddings + pgvector) | Live chat answered opening hours, warranty and financing from the PDF and refused questions the PDF does not cover |
| s2t7 | Test-drive workflow | Owner booked through the live chat; request saved once with status `new`, not presented as confirmed |
| s2t8 | Admin authentication and dashboard | Owner signed in on the live site; backend checks the Supabase JWT (ES256 via JWKS) and the `admin_users` allow-list |
| s2t9 | Vehicle and test-drive management screens | 10 cars visible in Admin › Vehicles (owner screenshot); owner changed the Alto request New → Contacted, stored as `contacted` |
| s2t10 | Conversation history and human handover | Owner's request for a human set the conversation to `handover` with a reason and time; owner reviewed it in Admin › Conversations with formatted text and photo galleries |
| s2t11 | Answers grounded in real showroom data | Prices, availability and policies come only from tools; the agent states demo-listing and unconfirmed-year notes |

## Database-level verification (final run)

- Vehicles: 10 rows, all active, each with 5 images (50 total). All 50 URLs are HTTPS Cloudinary
  links and return HTTP 200. Every listing is labelled "Demo listing" and states its estimated model-year range.
- Test drive: 2018 Suzuki Alto, 12 Dec 2026 10:00, status `contacted`, linked to the owner's conversation.
- Handover: that conversation has status `handover` and a stored reason and request time.
- Conversations: 10 conversations, 50 messages. The owner's conversation (22 messages) returns 3 photo
  galleries (Corolla ×5, Alto ×5 twice) and no photo URLs in the message text.
- Knowledge base: 1 document (`ready`), 62 chunks. Admin allow-list: 1 user.

## Tests

- Backend: `pytest` 98 passed (includes inventory, RAG, test drives, admin auth/permissions,
  agent tools, Cloudinary uploads, photo attachments and Markdown previews). External services are
  mocked in these tests; real-service checks are listed above and in `sprint-2.md`.
- Frontend: `vitest` 30 passed; `tsc --noEmit` and ESLint clean; production build succeeds.
- Live browser checks with screenshots: `screenshots/live-*.jpg`.

## Fixes made during verification

- Assistant replies are rendered as Markdown (raw HTML dropped, unsafe links removed); admin previews are plain text.
- Vehicle photos are delivered as structured attachments from the vehicle's database record and
  shown as an in-chat gallery with a larger-view popup, loading and broken-image states. Older replies
  saved with photo links are shown as galleries too.
- The agent now asks for one specific test-drive date and time instead of choosing one itself.

## Known limitations

- **Demo inventory.** The 10 cars come from a dataset that only identifies make, model, body type
  and colour. Year, price, mileage, transmission, fuel, condition and availability are demo values
  approved by the owner ("market competitive"), not checked against current listings. The photos
  come from third-party listings and some folders show more than one physical car; car7 and car9
  each contain one duplicated photo. Replace these with real stock before any public use.
- **Sample knowledge document.** The showroom guide PDF is sample content and can be replaced
  through Admin › Documents.
- **Free tiers.** Render sleeps after inactivity (first reply can take up to a minute); Gemini
  free quota causes occasional 429s, handled by retries and a fallback model.
- **Admin login limiter** is in memory, so it resets when the Render instance restarts.
- **WhatsApp** is Sprint 3 and not started.
