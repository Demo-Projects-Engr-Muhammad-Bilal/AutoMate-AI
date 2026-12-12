# AutoMate AI brand identity

Status: designed and implemented in Sprint 4. Pending owner review.

## Rationale

The symbol is a capital **A** drawn with two straight strokes and a pointed apex. Its crossbar is replaced by a single curved arc: the line of a car roof. One shape therefore reads as the initial of the product and as the profile of a vehicle, without any literal car clipart, robot head, circuit pattern or gradient.

- Geometry: two mitred strokes (5 units on a 48 unit grid) and one thinner arc (5.2 units) that sits behind them, so the arc ends are hidden under the legs and the joins stay clean at any size.
- Colour: ink for the A, the single brand blue for the arc. Nothing else is coloured.
- Wordmark: "AutoMate" in Corben Regular and "AI" in Corben Regular in the brand blue. Corben is used only for the wordmark, and not inside the symbol. The regular weight was chosen over bold because it stays elegant next to the thin symbol and keeps the identity quiet.
- The wordmark text is converted to outlines, so it renders identically everywhere without loading a font.

## Variants and where they live

All static assets are in `apps/web/public/brand/` (served at `/brand/...`). Backgrounds are transparent. "on-light" uses ink `#161616` and blue `#24409A`; "on-dark" uses `#ECECEA` and `#8FA6E8`. Contrast of the blue on its background is above 4.5:1 in both variants.

| Deliverable | Files | Use |
|---|---|---|
| Primary logo (symbol over wordmark) | `automate-logo-primary-on-light.svg`, `automate-logo-primary-on-dark.svg` | Documents, covers, large placements |
| Horizontal logo | `automate-logo-horizontal-on-light.svg`, `automate-logo-horizontal-on-dark.svg` | Website navigation, headers, footer |
| Standalone symbol | `automate-symbol-on-light.svg`, `automate-symbol-on-dark.svg`, `automate-symbol-mono.svg` (single colour, `currentColor`) | Avatars, watermarks, single-colour print |
| Compact | `automate-compact-on-light.svg`, `automate-compact-on-dark.svg` | Sidebar when collapsed and other spaces under 32 px (heavier strokes) |
| App icon and favicon | `automate-app-icon.svg`, `favicon.svg`, `apple-icon.png` (180), `icon-192.png`, `icon-512.png` | Blue rounded square with the white symbol |

Inside the application the logo is not loaded from these files. `apps/web/src/components/brand.tsx` exports `BrandMark` and `Wordmark`, which draw the same geometry inline and take their colours from the theme tokens (`foreground` and `primary`), so one component is correct in light and dark mode. The outlined wordmark paths are in `apps/web/src/lib/brand-paths.ts`. Browser icons are served from `apps/web/src/app/icon.svg`, `apple-icon.png` and `favicon.ico` (Next.js file conventions), and these replace the previous favicon.

Where it appears: website navigation and footer, admin sidebar (full and collapsed), sign-in and password-recovery screens, and the browser tab.

## Usage rules

- Keep clear space around the logo equal to the height of the arc (about a quarter of the symbol height).
- Minimum sizes: horizontal logo 96 px wide, symbol 16 px, compact symbol 12 px.
- Use the on-light files on light backgrounds and the on-dark files on dark backgrounds. Do not place the logo on photographs or busy backgrounds.
- Do not recolour, outline, add effects or shadows, stretch, rotate, or change the weight of the wordmark.
- Do not set the name in another typeface or place Corben inside the symbol.
- Use the compact symbol, not a scaled-down horizontal logo, below 32 px.

## Regenerating

`scripts/brand/generate_logo.py` produces every SVG (it needs `fonttools` and the Corben Regular font file from the Google Fonts repository, licensed under the SIL Open Font License). The PNG icons were rendered from `automate-app-icon.svg` in a headless browser. A contact sheet of all variants on both backgrounds is in `docs/sprint-4/qa/restraint3/logo/logo-sheet.png`.

## Known limits

- The arc is thinner than the legs on purpose, so at 16 px it becomes a small blue bridge near the apex. The compact variant thickens it for that reason.
- This identity has not been reviewed by the owner, and no trademark search has been done.
