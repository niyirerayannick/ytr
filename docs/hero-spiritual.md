# YTR living emblem revision ? 15 October 2026

## Element animation
| Element | Animation and meaning |
| --- | --- |
| Cross | Calm radiance begins the story, with a visible light segment descending toward the open Word. |
| Bible | Light travels along two page contours; a sweep is clipped to the traced Bible itself. Page illumination blooms before streams descend toward Africa. |
| Dove | Restrained hovering, a sweep through the actual silhouette and soft descending radiance; no cartoon wing flapping. |
| Fire / embers | Individual traced flame tips sway and lengthen at staggered speeds; descending sparks and rising ash connect the Word with the mission field. |
| Africa | A gold light band sweeps through the traced map, accompanied by inner illumination and edge radiance. Its outline remains fixed. |
| Globe | Slow 3px parallax and travelling blue arc highlights intensify near the end of the cycle, suggesting mission beyond Africa. |
| People | Six separate silhouette groups, each with clothing and equipment details, gently lift and incline with staggered timing. Torch halos respond to the incoming light. |
| Roots | Light sweeps upward through the original root artwork. Additional travelling root accents also flow upward toward the shared foundation. |

The major effects share an 18-second story clock: Cross ? Word ? revival/Africa ? receiving people ? living roots ? nations. Flames, ash and dove hovering continue gently between story beats. This replaces independent glow loops and the old single moving people band.

## Hero integration
- The current desktop layout, text, topic pills and devotion calls to action are retained.
- Transparent SVG paths contain no white background rectangle or embedded raster. The warm circular halo remains part of the hero CSS rather than the asset.
- Desktop reserves a separate visual column. At 900px and below, the complete emblem stays centered below the content; none of the core symbols are cropped away.
- Mobile reduces sparks to three and removes the second expanding wave, while retaining page light, Africa sweep, independent people, roots and mission arcs.
- Reduced motion stops every continuous movement and leaves the static branded composition, gentle light hierarchy and usable buttons.
- Decorative artwork is hidden from screen readers and non-focusable. Effects stay within the logo area, away from readable hero content.

## Technical
- Inline layered SVG, CSS keyframes and the existing small visibility observer; no new runtime JavaScript or animation library.
- Reusable partials: hero_logo_art.html and hero_logo_light.html. Styles are consolidated in the final emblem block of static/css/input.css.
- Static asset: static/branding/ytr-logo-layered.svg, about 127KB uncompressed. Browser-native SVG use references reuse original paths for sweep clipping.
- scripts/prepare-hero-logo.py reproducibly traces the official raster and applies hand-labelled silhouette regions. This is a color-reduced trace, not the original editable vector master; overlapping artwork is separated with region masks rather than reconstructed hidden anatomy.
- Six bounded silhouette animations and seven fixed particle nodes; no particle spawning, GIF or video. Transforms, opacity and dash motion do most of the work; bounded SVG glow filters supply radiance.
- Existing JavaScript pauses animation offscreen and when the document is hidden. Without JavaScript, the HTML still contains the artwork and CSS supplies motion; without animation support, it stays static.
- Rebuild with scripts/prepare-hero-logo.py (build-only Pillow, numpy, OpenCV), then npm run build:css.

## QA
The browser suite exercises 320, 375, 390, 768, 1024 and 1440px in normal and reduced motion, each with live/upcoming/no-session CTA states. In addition to checking overflow, console errors, keyboard focus and offscreen pausing, it samples eleven important animated elements at five times in the story and asserts that their rendered styles change. It verifies that six individual people are present. Reduced-motion cases require zero active hero animations.

Physical phone performance and visual playback on physical devices are not benchmarked. Screenshot inspection verifies composition; the timeline assertions verify changing rendered states rather than a physical frame-rate guarantee.

### Verified results
| Width | Normal motion | Reduced motion | Overflow / console errors |
| --- | --- | --- | --- |
| 320 | Pass | Pass | None |
| 375 | Pass | Pass | None |
| 390 | Pass | Pass | None |
| 768 | Pass | Pass | None |
| 1024 | Pass | Pass | None |
| 1440 | Pass | Pass | None |

All 12 Chromium tests passed in one run (2.0 minutes), covering 36 page states. The 320px and 1440px screenshots were visually reviewed. CSS build, Django system check and git diff whitespace check passed. The CSS build retains the existing outdated Browserslist database notice. Final result: the existing layout is preserved, with individually animated symbols contributing to a connected story and no white asset background.
