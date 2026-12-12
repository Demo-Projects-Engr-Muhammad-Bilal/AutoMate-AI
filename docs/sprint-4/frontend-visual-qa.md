# Sprint 4 frontend redesign: visual QA record

Status: **built and checked by the engineer; owner review pending.** The UI/UX redesign task in `index.html` stays unticked until the owner has reviewed it on the deployed site.

## How the screens were checked

Real rendered screenshots from headless Edge (puppeteer-core) against the Next.js dev server, talking to a local demo API (SQLite, mock LLM, throwaway test tokens). The demo data mirrors the live inventory (10 cars with real Cloudinary photos). Nothing here touched production data.

| Viewport | Size |
|---|---|
| Desktop | 1440 x 900 |
| Tablet | 820 x 1180 |
| Mobile | 390 x 844 |

Both themes (light, dark) were captured for each. Files are in `docs/sprint-4/qa/`:

- `before/`: the rejected UI, for comparison.
- `final/`: public home, sign-in, password recovery, overview, vehicles, test drives, knowledge base. Desktop, tablet and mobile, light and dark.
- `a2/`: the three-pane inbox at tablet and mobile (a selected waiting conversation). `a1/`, `a3/`, `a4/`: intermediate review shots.
- `dlg/`: the vehicle detail dialog with gallery.

The inbox was reviewed with a conversation open (the wide three-pane view needs one selected); it is not part of the unselected `final/` set.

## What was verified visually

- Corben renders as the display face (headlines, figures, prices, brand) and Figtree as the working face (forms, tables, chat, navigation) on every screen. No layout shift on load (fonts are self-hosted through `next/font`, `display: swap`).
- Light and dark both hold contrast on cards, badges, status chips and the hero glow.
- Admin sidebar collapses to a sheet on tablet and mobile; the inbox shows list then thread on narrow screens with a back button, and a details column only at 1500px and wider.
- Inventory, test drives and documents are cards or rows with their own mobile layout rather than shrunken tables.
- Empty, loading and error states exist for the inbox, vehicles, test drives, documents and the public catalogue.

## Problems found during review, and fixed

1. Public home crashed in dev: `useTheme` was only provided inside the admin shell. The provider now lives in the root layout.
2. Inbox thread overflowed horizontally at tablet and mobile (bubbles and the action row clipped). Fixed with `min-w-0` containers, the details column moved to a wider breakpoint, and the list and thread switching at `lg`.
3. Inbox header took too much height at small sizes. A compact page header is used there.
4. Heavy Corben weight on section headings looked clumsy; h2 uses weight 400.
5. "Whatsapp" label casing and "Cvt" now read WhatsApp and CVT.
6. Dialog and sheet titles were falling back to Figtree; forced to Corben.
7. Documents rows were cramped at tablet width; actions wrap below until the xl breakpoint.

## Automated checks (actual results)

| Check | Result |
|---|---|
| Backend `pytest` (apps/api) | 136 passed |
| Frontend `vitest` | 37 passed (7 files) |
| `tsc --noEmit` | clean |
| `eslint src` | clean |
| `next build` | succeeds, 10 routes |

Two inbox test assertions were updated to match the new markup (the assignee shows as the email's local part; the "AI is paused" text now appears in both the status band and the details column). Behaviour covered by the tests is unchanged.

## Not covered, stated plainly

- No screen-reader run and no automated axe audit. Accessibility rests on semantic markup, labelled controls, focus rings, skip links, `aria-live` status regions and reduced-motion support, checked by reading the code and screenshots.
- No real-device testing; mobile is emulated by viewport size.
- Screenshots use demo data and a mock LLM, so the live chat reply content was not part of this review.
- The dev-only console message about `cacheComponents` instant navigation on admin routes appears in the dev server and is not a production issue.
- Owner review of the deployed site has not happened yet.

---

## Addendum: assistant drawer and hero correction

Requested change: remove the permanently visible chat panel, add one prominent "Talk to AutoMate AI" call to action, and open the existing chat in a shared right-side drawer.

### What changed

- The landing hero is now a centred layout: brand, headline, description, one large pill CTA ("Talk to AutoMate AI"), a quiet "browse the cars" link and the three steps. No chat is on the page by default.
- `AssistantDrawer` (Base UI dialog) holds the one `ChatWindow`. The hero CTA, the navbar "Assistant" button and "Ask about this car" all open it. It is kept mounted while closed so the conversation, an in-flight reply and the composer text survive closing. The backend, agent, persistence and handover polling are unchanged.
- CTA animation: a 3.6 s breathing cycle from scale 1 to 1.035 with a soft glow; paused on hover and focus; removed entirely under `prefers-reduced-motion`.
- Scrollbar: the message log uses a thin scrollbar with a transparent track and a subtle thumb (`scrollbar-width: thin`, `scrollbar-color`), with a WebKit fallback that hides the arrow buttons. The white track is gone.
- Layout: header and composer are `shrink-0`; the log is `flex-1 min-h-0 overflow-y-auto`, and the drawer itself never scrolls. Auto-scroll follows new messages only when the reader is already near the bottom (or just sent a message), and it jumps to the newest message when the drawer reopens.
- Mobile: the drawer is full width and `100dvh`; "New chat" collapses to an icon, the "Cars" nav link is hidden, and the composer respects the bottom safe-area inset.

### Evidence

Before and after screenshots are in `docs/sprint-4/qa/drawer/` (`before/` holds the old landing page with the permanent chat panel). After shots are named `<viewport>-<theme>-<step>.png`: closed, open, conversation, long conversation, new chat.

Rendered checks were run by script in headless Edge (`qa/drawer/e2e-drawer-check.js`) against a local demo API with a mock assistant. Result: **76 of 76 checks pass** across desktop and mobile, light and dark:

| Check | Result |
|---|---|
| Drawer closed on first load | pass |
| Hero CTA opens it; navbar "Assistant" opens the same one; only one composer exists in the page | pass |
| "Ask about this car" opens it with the question filled in | pass |
| Escape and the close button close it; focus returns to the CTA | pass |
| 14 Tab presses keep focus inside the drawer | pass |
| Page scroll locked while open | pass |
| Drawer width 520 px on desktop, full width on mobile | pass |
| Send and receive; reopen keeps the conversation; New chat clears it | pass |
| Long conversation: only the log scrolls, newest message in view, composer stays at the bottom, no horizontal overflow | pass |
| Scrollbar computed as thin with a transparent track | pass |
| Breathing animation runs; `prefers-reduced-motion` turns it off | pass |

Also: frontend unit tests 37 pass, ESLint and `tsc` clean, production build succeeds.

### Not covered

- The mobile on-screen keyboard was not tested on a real device. The layout uses `100dvh` and the safe-area inset, which is the standard approach, but it is unverified on iOS Safari and Android Chrome.
- Replies in these screenshots come from a mock assistant, not Gemini.
- Firefox and Safari scrollbar rendering were not checked; they use the standard `scrollbar-color` properties and degrade to the default bar.
- Owner review is still pending, so the UI/UX task stays unticked in the tracker.

### Follow-up: fixed assistant launcher

A floating "Talk to AutoMate AI" button is now fixed at the bottom-right (icon only on mobile, with the safe-area inset respected). Rendered check in headless Edge on desktop and mobile: its viewport position is identical at the top of the page and after scrolling 1800px; it opens the same drawer; the drawer covers it while open; focus returns to it on close. The footer has bottom padding so the button never hides footer text. The earlier 76 drawer checks were re-run and still pass. Screenshot: `qa/drawer/desktop-light-6-fixed-launcher-scrolled.png`.

### Follow-up: 3D hero and new home-page sections

- **Hero:** two columns on wide screens. Left: headline, description, the "Talk to AutoMate AI" button. Right: an interactive 3D car on a turntable with two floating info chips. On tablet and mobile the car sits under the button.
- **The 3D car is original.** It is built in code with three.js (cobalt body, brass accent line, chrome rims, lit with a studio environment). No third-party model is used, so there is no licence to attribute and no model file to download. three.js itself loads lazily after first paint. It turns slowly, can be dragged, responds to the left and right arrow keys, pauses when off-screen or when the tab is hidden, and stays still under `prefers-reduced-motion`. If WebGL is unavailable, the brand mark is shown instead.
- **New sections:** How it works, Our story, Why AutoMate (four principles), FAQ (native `details` accordion), and a closing call to action. The navbar gained Our story and FAQ links.
- **Copy:** "Our story" and the FAQ are written from how the system actually behaves. They deliberately contain no founding date, owner name, address or statistics, because none were provided. The showroom should replace "Our story" with its real history.

Evidence: `qa/home3d/` holds the hero and full-page shots at desktop, tablet and mobile in light and dark, and two angles of the car (`car-a.png`, `car-b.png`). No horizontal overflow at any size. ESLint clean, 37 unit tests and the production build pass, and the 76 drawer and launcher checks still pass.

Limits: the car is a stylised model, not a photoreal one. Rendering was checked in headless Edge with software WebGL; real GPU performance on low-end phones was not measured. The screenshots were taken with reduced motion, so rotation itself was checked by dragging, not by watching the idle turn.

## Follow-up: design correction, removing the generated look

Direction and diagnosis: `frontend-design-correction.md`. Before shots (the previous design): `qa/restraint/before/`. After shots: `qa/restraint/after/`.

Changed: neutral palette with one blue for actions, no gradients, glows, blobs, halos, chips, pills, icon tiles, ghost numerals, entrance or idle animation; one 6 to 8px radius scale; hairlines instead of shadows; Corben reserved for the wordmark, the home headline and page titles; the 3D car (and the three.js dependency) replaced by a photograph of real stock; the public sections are typographic rows, not repeated cards; the dashboard is lists and a table, status is small text with a dot.

Checks run on the local demo (mock LLM, SQLite): ESLint, `tsc`, 37 unit tests and the production build pass; 76 of 76 drawer checks and the fixed-launcher checks pass (the old "breathing animation" check now asserts there is no idle animation). Screenshots reviewed: home desktop and mobile in light and dark, admin overview, vehicles, inbox, test drives, documents and login, and the assistant drawer.

Not covered: tablet and mobile admin screens were re-rendered but only the home page and desktop admin were inspected closely in this pass; no real-device testing. Owner review is still pending, so the UI/UX tracker tasks stay unticked.

## Follow-up: logo, 3D hero car and footer

Documents: `brand-identity.md`, `hero-3d-model.md`. Screenshots: `qa/restraint3/before/` (the previous restrained design) and `qa/restraint3/after/`; the logo sheet is `qa/restraint3/logo/logo-sheet.png`.

Changed: new logo set (symbol, horizontal, primary, compact, favicon and app icons) replacing the old mark everywhere; a real PBR car model in the hero (right column) with a poster fallback; the footer rebuilt from verified content only (no contact details, social accounts, WhatsApp or legal links, because none exist or are configured).

Verified on the local demo with a scripted run (16 of 16 checks): poster shown first and replaced by the canvas; canvas on the right and not overlapping the headline or the button; no horizontal overflow; dragging and the arrow keys turn the car; no animation frames while idle; with WebGL disabled the poster stays and the page works; the three footer anchors resolve and the footer buttons open the assistant with the request filled in; the footer contains no phone, email, address or social text; the favicon links point to the new icon; the new logo is on the home page, sign-in screen and admin sidebar. Also ESLint, `tsc`, 37 unit tests and the production build pass.

Not verified: real-GPU frame rate and low-end phones; Safari and Firefox rendering (only Edge was driven); the footer on a wide tablet beyond the screenshots. The tracker stays unchanged until the owner has reviewed the redesign.
