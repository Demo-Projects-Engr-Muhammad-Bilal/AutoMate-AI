# AutoMate AI frontend design system

Status: implemented in `apps/web` (tokens in `src/app/globals.css`, fonts in `src/app/layout.tsx`). Written before the screens were rebuilt; changes made while building are noted at the end.

## 1. Direction

**Subject.** A single car showroom and its staff. Two audiences: shoppers who want to browse cars and ask questions, and showroom staff who work through conversations, bookings and stock all day.

**Gamma-inspired, not Gamma.** What is taken from Gamma.app is the quality bar: a bright, airy canvas; large confident headlines; one soft, saturated glow of colour behind the hero instead of many decorations; rounded, softly elevated content surfaces; pill-shaped controls; a quiet top bar; and restrained motion. What is not taken: its logo, wordmark, copy, illustration style, purple-pink gradient or layouts.

**AutoMate identity.** The showroom floor under good light: clean white surfaces, deep enamel blue paint, a brass accent for the things that cost money or need attention. Corben, a soft and slightly old-fashioned serif, gives headings a warm, trade-sign character that suits a showroom and stays friendly next to the clean sans.

**The one memorable thing.** The public hero: a very large Corben headline over a soft cobalt glow, with the live chat card sitting in it. Everything else stays quiet so that moment lands. Inside the product the memorable element is the Corben page title and the large Corben figures on the overview.

**Rejected defaults** (from reviewing the first plan against the skill's checklist): cream page with terracotta accent (it is the Claude theme's own look, and meant nothing for cars); a row of identical rounded stat cards with a gradient wash (kept stats but ordered them by what needs action and gave them different weights); ALL-CAPS eyebrows (removed); numbered feature markers (the content is not a sequence, so none); icon-in-a-square feature rows (replaced with real inventory).

## 2. Typography

| Role | Family | Use |
|---|---|---|
| Display | **Corben** 700 (400 for large numerals) | Brand wordmark, page titles, section headings, hero, big figures, card titles on the public site |
| Text | **Figtree** (variable, 400 to 700) | Everything operational: navigation, tables, forms, labels, chat messages, buttons, badges, body copy |

Both load through `next/font/google` with `display: swap` and automatic size-adjusted fallbacks, so there is no layout shift. Corben is never used below 1.125rem, in dense tables, in form labels or in chat messages.

Scale (rem, line height, tracking). Admin sizes are the same family, one step down from public.

| Token | Size | Line | Tracking | Family and weight | Where |
|---|---|---|---|---|---|
| `display` | clamp(2.5, 6vw, 4.25) | 1.04 | -0.02em | Corben 700 | Public hero |
| `h1` | clamp(1.75, 3vw, 2.25) | 1.12 | -0.015em | Corben 700 | Page titles |
| `h2` | 1.375 | 1.2 | -0.01em | Corben 700 | Section titles |
| `h3` | 1.0625 | 1.3 | 0 | Figtree 600 | Card and panel titles |
| `body` | 0.9375 | 1.55 | 0 | Figtree 400 | Default text |
| `small` | 0.8125 | 1.45 | 0 | Figtree 400/500 | Secondary text |
| `micro` | 0.75 | 1.35 | 0.01em | Figtree 500 | Timestamps and counts only; never the only place a fact appears |

Line length for prose stays under 70 characters. Numbers in tables use tabular figures.

## 3. Colour (OKLCH)

The token names are the shadcn/Claude-theme set, so every shadcn component keeps working. The Claude theme's structure is preserved (surface, card, popover, muted, accent, border, input, ring, sidebar, chart); its terracotta primary and cream neutrals are replaced, because they carried no meaning for a car showroom and are the most common look in this kind of product. The previously added status tokens (`success`, `warning`, `info`, `danger`) are kept.

| Name | Light | Dark | Use |
|---|---|---|---|
| canvas (`background`) | `oklch(0.985 0.004 95)` | `oklch(0.165 0.022 265)` | Page |
| surface (`card`) | `oklch(1 0 0)` | `oklch(0.215 0.026 265)` | Cards, panels |
| ink (`foreground`) | `oklch(0.2 0.035 265)` | `oklch(0.95 0.008 265)` | Text |
| enamel (`primary`) | `oklch(0.47 0.2 264)` | `oklch(0.72 0.15 264)` | Primary actions, links, focus |
| brass (`accent-brass`) | `oklch(0.8 0.14 85)` | `oklch(0.82 0.13 85)` | Prices, "needs a person" marker, highlights |
| mist (`muted`) | `oklch(0.955 0.008 265)` | `oklch(0.26 0.028 265)` | Quiet fills |

Contrast: ink on canvas and primary-foreground on enamel are above 7:1; muted text is at least 4.5:1 on canvas and surface in both themes. The hero glow is decorative and sits behind text that does not depend on it.

## 4. Space, shape, elevation

- Spacing: Tailwind's 4px scale; page padding 16 / 24 / 32 at mobile / tablet / desktop; sections 48 to 96 on the public site, 24 to 32 in the admin. Content max width 1200 (public), 1400 (admin).
- Grid: 4 columns mobile, 8 tablet, 12 desktop.
- Radius: base `0.875rem`. Cards `1.25rem`, controls `0.75rem`, chips and status pills fully round, images `1rem`.
- Elevation: three steps. `shadow-rest` (hairline + 1px shadow) for cards, `shadow-raised` for hovered cards and popovers, `shadow-float` for dialogs and the chat card. Shadows are tinted with the ink colour, not black.
- Borders are low-contrast; surfaces separate by tone and shadow first.

## 5. Components (shadcn/ui underneath)

- **Buttons.** Primary (enamel, pill on public pages, `rounded-xl` in the admin), secondary (mist), outline, ghost, destructive (danger tone, always confirmed in a dialog). Heights 36 / 40 / 48. One primary per view region.
- **Inputs.** 40px tall, 12px radius, visible label above, helper or error text below, error shown with colour and an icon plus text.
- **Selects.** The shadcn `Select` replaces native `<select>` for status and availability.
- **Tables.** Used for dense lists (test drives). Sticky header on scroll areas, 48px rows, hover tint, tabular numerals. Vehicles use image-led cards instead.
- **Badges.** Pills with an icon or dot plus a text label; colour is never the only signal.
- **Navigation.** Public: slim top bar with wordmark and three links, collapsing to a sheet on mobile. Admin: grouped sidebar (Workspace, Showroom), counts on Inbox and Test drives, user menu in the footer, collapsible to icons; on mobile a sheet.
- **Feedback.** Toast-style inline confirmations through a small `useToast`-free pattern (status line that announces via `aria-live`), skeletons for first loads, empty states that name the next action, destructive confirmations in a dialog.
- **Icons.** Lucide, 16px in controls, 20px in navigation, stroke 1.75.

## 6. Interaction states

Hover raises a surface one elevation step or tints it; active presses 1px; focus is a 2px enamel ring with a 2px offset (visible on both themes); disabled drops to 50% opacity and removes pointer events; loading disables the control and changes its label ("Saving"); error uses the danger tone with an icon and message.

## 7. Motion

Purposeful only: 150ms colour and shadow transitions, dialog and dropdown enter/exit from shadcn, one entrance of the hero on load, skeleton shimmer. Everything is wrapped in `prefers-reduced-motion` so it stops when requested.

## 8. Layout and responsive rules

Breakpoints: `sm` 640, `md` 768, `lg` 1024, `xl` 1280.

- **Inbox.** Mobile: list, then thread as a full screen with a back button. Tablet (md to xl): two panes (list 320px, thread). Desktop (xl and up): three panes (list 340px, thread, customer details 300px).
- **Vehicles.** 1 / 2 / 3 / 4 columns of cards by width; filters collapse into a row that scrolls horizontally on mobile.
- **Overview.** Needs-attention strip first, then figures, then the seven-day chart beside recent conversations on desktop and stacked below.
- **Public.** Hero stacks headline, then chat, then inventory on mobile; headline beside chat from `lg`.

## 9. HCI decisions

Learnability: plain, consistent names (a conversation that needs a person says "Needs a person" everywhere). Recognition over recall: every screen shows its own state and next action; the inbox keeps the customer, channel and holder visible while replying. Feedback: every action confirms in place. Error prevention: destructive actions confirm; sends are idempotent; the composer explains why it is locked. Efficiency: Enter sends, tabs for views, counts show where work is. Accessibility: semantic landmarks, one `h1` per page, labels on every control, focus ring, aria-live status, 44px touch targets on mobile.

## Changes made while building

- H2 uses Corben 400 (700 looked heavy next to figures).
- Brass badges and a `dot` badge variant were added; handover status uses brass, not red, so urgency reads as attention rather than error.
- `ThemeProvider` moved to the root layout so the public site can use the theme toggle.
- Shared pieces added: `Wordmark`/`BrandMark`, `VehicleImage`, `ConfirmDialog`, `AuthLayout`.

Full review notes are in `frontend-visual-qa.md`.
