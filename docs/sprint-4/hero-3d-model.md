# Hero 3D car model

Status: implemented in Sprint 4. Pending owner review.

## Concept

A premium performance sedan, shown in a front three-quarter view on a quiet neutral page, in dark graphite with a satin clearcoat. No glow, no neon, no particles, no floor reflection, and no automatic spinning. The page stays editorial and the car is the one product visual.

## Source and licence

- Model: "Car Concept" from the Khronos glTF Sample Assets repository, `Models/CarConcept` (https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept).
- Licence of the files: Creative Commons Attribution 4.0 International (CC-BY 4.0), with the Khronos trademarks and logos excluded from that licence. The asset's own notes say it was started from a public-domain (CC0) concept-car model by "Unity Fan" on Sketchfab, optimised and converted to glTF by Khronos.
- Attribution (required by CC-BY 4.0): "Car Concept" by Khronos Group, derived from a CC0 model by Unity Fan, licensed under CC BY 4.0. Modified: parts removed, graphite colour variant applied, textures recompressed. The credit is kept in this document; add it to a public credits page if one is created.
- The source model carries the Khronos logo (on the licence plate texture and on the tyre sidewall). Both textures were replaced with plain dark textures and the licence plate mesh was removed, so no Khronos mark is shipped or shown.
- An earlier attempt used a procedurally built car; it looked toy-like and was removed. A car from the three.js examples folder was not used because its licence could not be verified.

## What was changed

Pipeline scripts are in `scripts/hero-model/` (run in order 1 to 4). The original is 11.8 MB.

1. Removed meshes that cannot be seen from outside: engine, wipers, brake pads, hood interior, most interior trim and seat frames, floor, door cards, licence plate.
2. Selected the "Torched Graphite" variant and removed the variant extension and the other colours' materials and textures.
3. Re-encoded textures to WebP (maximum 1024 px; the 2048 px body texture became 1024).
4. Rebuilt the GLB with only the data in use.

Result: `apps/web/public/models/automate-hero-car.glb`, 4.77 MB on disk (about 2.8 MB with Brotli, 3.6 MB with gzip), 50 meshes, 18 materials, 11 textures. Poster: `automate-hero-car-poster.webp`, 36 KB.

At run time (`apps/web/src/components/hero-car.tsx`): iridescence is switched off, the paint is deepened slightly, and the glass is drawn as dark tinted transparency instead of a transmission pass, which is cheaper and reads better on a light page.

## Rendering approach

- three.js with `GLTFLoader` and a generated room environment for reflections. ACES tone mapping, no shadow maps; the shadow is one soft ellipse texture.
- three.js (about 80 KB Brotli per lazy chunk, loaded in two chunks) and the model are loaded only after the page is idle (`requestIdleCallback`). The first paint contains no three.js and no model.
- Render on demand: the canvas draws a frame only while the car is moving. There is no continuous loop, so an idle page costs nothing. Rendering also pauses when the car is off screen or the tab is hidden.
- Pixel ratio is capped at 2. The canvas follows its container size.
- Interaction: drag to turn (with short inertia), left and right arrow keys when the canvas is focused. The car settles once into its three-quarter view in 1.4 s on load and then stays still.
- Reduced motion: no settle and no inertia; the car appears in its final position.

## Fallbacks

- The poster is the same view rendered from the model. It is shown while the model loads and stays when WebGL is unavailable or the model fails to load. Screen readers are told "The 3D view is not available on this device" in that case.
- The canvas has an accessible name and describes how to turn it.

## Layout

Desktop: headline, description and the assistant button on the left; a 5:4 car on the right in the same width column. Tablet and mobile: the text first, then the car below it at full width. No overlap with text or controls and no horizontal overflow at 1440, 820 and 390 px wide.

## Performance notes and limits

- Headless checks used software rendering (SwiftShader), so frame rates there say nothing about real devices. Real-GPU and low-end phone performance has not been measured.
- The model is 2.8 MB over the wire on a fast connection and is only fetched when the page is idle; users on slow connections see the poster first. A mesh-compressed version (Draco or Meshopt, vertex quantisation) would be smaller but needs tooling that was not used here.
- The car is a concept car, not a specific vehicle on sale, and is not part of the showroom's stock. It is decoration for the hero only.

## Content Security Policy

The production policy needed `blob:` in `connect-src`: three.js decodes the model's WebP textures from blob URLs, and without it the textures fail to load (the wheels render white). This was found on the live site, not in local development, because the local server sends no CSP.
