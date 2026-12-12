# Sprint 4 design correction: removing the generated look

This replaces the visual direction in `frontend-design-system.md` where the two disagree. The token names and the component structure stay; the values, the layouts and most of the decoration change.

## 1. Diagnosis: what made the pages look AI-generated

Read from the rendered screenshots in `qa/restraint/before/`.

| Where | The tell |
|---|---|
| Hero | A cyan and blue gradient wash behind the headline, a pill eyebrow with a coloured dot, floating info chips, a toy-like 3D car, and a pulsing, haloed pill button with a sparkle icon and a status dot. Five effects, none of them carrying information. |
| Every public section | The same rounded card repeated, an icon in a tinted square, giant ghost numerals on cards that are not a sequence, and a tracked ALL-CAPS label above every heading. |
| Type | Corben 700 at 36 to 72px on every heading, and on prices and figures. The font stopped being a signature and became a texture. |
| Colour | One saturated cobalt on buttons, links, icon chips, charts, avatars, active states and glows, plus a brass second accent that appeared as rings, dots and chart bars. |
| Admin | Overview built from coloured attention cards with tinted rings, shadowed rounded-2xl panels, pill badges with a ring and a tint, tinted avatar circles, pill tabs. A vehicle list as a card grid where a table is the right tool. |
| Shape | Radius of 14 to 24px on everything and `rounded-full` on buttons, so hierarchy by shape disappeared. |
| Copy details | Middle-dot meta strings ("White · Hatchback") and decorative status labels. |

## 2. What is removed

- All gradients, glow tokens, blurred blobs, halos, ring shadows and the breathing animation.
- The 3D car and the three.js dependency. A toy model is the wrong signal for a used-car showroom; real photography of real stock replaces it.
- Floating chips, tinted icon squares, ghost numerals, brass accent, ALL-CAPS eyebrows, pill eyebrows, entrance animations and hover lifts.
- Tinted avatar circles, coloured attention cards, ring-and-tint badges, pill tabs.
- Middle-dot meta strings.

## 3. What is simplified

- One radius for controls and surfaces (6 to 8px). No fully rounded buttons.
- Shadows only on things that float above the page (dialogs, the assistant drawer). Everything else uses a one-pixel hairline or just whitespace.
- Status is shown as small text with a dot, not as a filled badge. Colour appears only for states that need action.
- Cards only where content is a self-contained object (a vehicle in the catalogue, a form). Steps, principles and FAQ become plain typographic rows divided by hairlines.
- The dashboard is built from tables, lists and one plain chart, not a collection of cards.

## 4. The replacement identity: a quiet showroom floor

The page is the matte floor and the signage; the cars are the content. The interface stays neutral so photography and numbers carry the page, and uses the brand blue only where a person can act.

Colour (OKLCH in code, hex approximations here):

| Role | Light | Dark |
|---|---|---|
| Page | #F7F7F6 neutral, not cream | #131313 charcoal, not navy |
| Surface | #FFFFFF | #1B1B1B |
| Ink | #161616 | #ECECEA |
| Muted text | #686866 | #A3A3A0 |
| Hairline | #E3E3E0 | #2B2B2A |
| AutoMate blue (the only accent) | #24409A | #8FA6E8 |

The blue is used for primary buttons, links, the focus ring and the brand mark. Semantic colours (amber for "needs a person", green for ready, red for failure) appear only as small text and dots.

Type: Corben 700 for the wordmark and the home headline only; Corben 400 at a modest size for page and section titles; Figtree for everything else including prices and figures (tabular numbers). Scale: 12.5, 14, 15 body, 17, 22, 28, and a home headline between 40 and 56px. Sentence case everywhere, no tracked caps, no gradient text, no single highlighted word.

Motion: only responses to an action (drawer, dialog, accordion, hover colour). No idle animation of any kind.

## 5. How the public site and the dashboard differ

- **Public site**: editorial and photographic. Generous whitespace, left-aligned, a large photograph of a real car from stock in the hero, a catalogue without card borders (photo, name, price), and prose for the story. One assistant button, solid, plain.
- **Dashboard**: dense and tabular. A text sidebar, a table for each list, one-line summaries instead of tiles, and the inbox as the main workspace. Corben appears only in the page title.

## 6. Self-review of this plan

Compared against the common generated defaults: it avoids the cream and terracotta pairing, the black and acid accent, the newspaper rules layout and the SaaS card kit. The one risk is "photo on the right, text on the left" as a hero layout; it is kept because the photograph of the actual stock is the most characteristic thing a showroom can show. The decision to drop the 3D car is deliberate and reverses an earlier request, because it works against this brief.
