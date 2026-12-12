# Frontend visual audit

Date: 2026-12-12. Scope: every route and the shared components, inspected as rendered pages (desktop 1440x900, light theme) against a local demo build with real vehicle data. "Before" screenshots are in `docs/sprint-4/qa/before/`.

Routes audited: `/`, `/admin/login`, `/admin/forgot-password`, `/admin/reset-password`, `/admin`, `/admin/conversations`, `/admin/vehicles`, `/admin/test-drives`, `/admin/documents`.

## Verdict

The interface works but reads as a default admin template. It has no identity, little hierarchy, and the public site does not show a single car. The Sprint 4 theme work swapped colours without changing how anything is composed.

## Findings

### Brand and typography
- **T1. No typographic identity.** One system font stack for everything. Headings are the same family, nearly the same weight and only slightly larger than body text, so pages have no focal point.
- **T2. No scale.** Heading sizes are chosen per page (`text-xl`, `text-2xl`, `text-4xl`). Line height and letter spacing are defaults.
- **T3. A tracked-out all-caps eyebrow ("TALK TO THE SHOWROOM") above the home headline.** This is a template tell and adds no information.
- **T4. Brand mark is a text string with an amber full stop on the public site and a terracotta square on the admin.** The two surfaces do not share an identity.

### Colour and surfaces
- **C1. Two palettes in one app.** The public page and chat use hard-coded `stone-*`, `amber-*` and `#f5f2ec`; the admin uses the Claude theme tokens. They sit side by side (cream page, yellow send button, terracotta admin buttons).
- **C2. Terracotta on cream everywhere.** It is the Claude-theme default and carries no meaning for a car showroom. Status colours (success, warning, danger) are the only other colour on screen.
- **C3. Flat surfaces.** Cards, table wrappers and panels are all the same white rectangle with a 1px ring. There is no elevation scale, so nothing reads as primary.
- **C4. Dark mode is a recolour of the same layout**, and several raw components (native selects, the AI bubble) were too bright until patched.

### Layout and information architecture
- **L1. Public site shows no inventory.** A showroom website with no cars. Vehicle discovery only happens inside the chat.
- **L2. Home page hierarchy is inverted.** The most useful thing (the chat) is a plain white box beside a vague headline and three icon rows.
- **L3. Overview page is twelve identical count cards in three groups.** No trend, no ordering by what needs action, no quick links to the work (waiting conversations, new bookings).
- **L4. Vehicles page is a text table with no photos.** Photography is the main reason people look at a car listing, and the admin never shows it. Availability is a native `<select>` per row. There is no sorting, no filter other than free text, no pagination, and no detail view.
- **L5. Test drives and documents are bare tables.** No status summary, no search, no grouping by date or by processing state.
- **L6. Inbox is a decent two-pane layout but visually flat.** The list rows give the same weight to every field, the customer has no avatar or contact panel, and the thread header, actions and state compete in one cramped row. AI versus human handling is a small badge.
- **L7. Login is a bare form on a cream page** with no brand presence.
- **L8. Sidebar is a stock shadcn sidebar** with no grouping, no counts other than Inbox, and a user menu that is clipped at the bottom.

### Components and states
- **S1. Native `<select>` controls for status and availability** look different on every operating system and cannot be styled to the theme.
- **S2. Buttons have one visual hierarchy** (primary terracotta, ghost text). Destructive actions ("Deactivate") look like normal ghost buttons and confirm through `window.confirm`.
- **S3. Empty and loading states are a grey sentence or three grey bars.** They give no next step.
- **S4. Success feedback is mostly absent.** After claim, resolve, save or upload nothing confirms the result except the list changing.

### Accessibility and responsiveness
- **A1. Focus rings exist (shadcn default) but are low-contrast on the cream background.**
- **A2. Small text (`text-xs`, 12px) carries meaningful data** (assignee, delivery state, timestamps) in muted grey, close to the AA limit.
- **A3. Tablet width (820px) was never designed.** Tables scroll sideways; the inbox collapses to a mobile layout at 768px even when there is room for two panes.
- **A4. Motion:** none, except default transitions. Reduced-motion is not an issue today but needs to stay that way once motion is added.

### Code-level causes
- Hard-coded palette classes in `app/page.tsx`, `features/chat/chat-window.tsx`, `components/chat/vehicle-gallery.tsx`, `app/admin/test-drives/page.tsx`, `components/ui/badge.tsx`.
- Page headers, empty states and table wrappers are repeated per page instead of shared.
- No design tokens for type, radius steps, elevation or spacing rhythm beyond the shadcn defaults.

## What stays

Behaviour and structure that work and are covered by tests: the auth guard and context, the data hooks, the inbox state machine (claim, reply, resolve, resume, retry), the chat transport and polling, role-aware controls. The redesign changes presentation and composition, and adds public vehicle browsing on top of the existing public `GET /api/vehicles` endpoint.
