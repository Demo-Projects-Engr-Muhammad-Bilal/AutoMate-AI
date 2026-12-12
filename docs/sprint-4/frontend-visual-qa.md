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
