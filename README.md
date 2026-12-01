# LowKey Smoke Co. — website

Static site (HTML + CSS + vanilla JS). Upload the folder as-is to any host (Netlify, Vercel, cPanel, S3…).

## Pages
| File | Content |
|---|---|
| `index.html` | 3D hero, categories, store photos, why LowKey, visit teaser, socials |
| `catalog.html` | 6 categories with photos, pricing note (catalog only) |
| `about.html` | Story, mission, vision, values, gallery, service area |
| `visit.html` | 3D map with fly-in + animated routes, hours, storefront |
| `contact.html` | Contact info, Google map, contact form |
| `404.html` | Not-found page |

## Libraries (CDN)
- **Three.js r158** (`three.min.js`) — 3D extruded logo, lights, neon, smoke puffs
- **GSAP 3.12.5** — drop / bounce / camera-shake timeline
- **MapLibre GL JS 4.7.1** + **OpenFreeMap** tiles (no API key) — 3D map
- **OSRM public router** — driving routes on the map (falls back to an arc if unavailable)
- **Google Fonts** — Chakra Petch, Inter, JetBrains Mono
- Smoke background: custom WebGL shader (`js/smoke.js`), no library

## Things to finish before launch
- **Contact form:** add `data-endpoint="https://formspree.io/f/XXXX"` (or similar) to `<form id="contactForm">` in `contact.html` once the receiving email is approved.
- **Map pin:** `STORE` in `js/visit-map.js` and `LAT/LNG` in the JSON-LD are set to the Valle Vista Shopping Center (291 Hwy & Chipman Rd). Confirm against the Google Business Profile pin.
- **Domain:** canonical URLs, sitemap and Open Graph use `https://lowkeysmokeco.com`.
- For heavy traffic, replace the OSRM demo router with precomputed routes or a paid routing API.

## Editing
- Colors / fonts: top of `css/styles.css` (`:root`).
- Hero: `CONFIG` at the top of `js/hero3d.js` (neon color, extrusion depth, minimum brightness).
- Smoke density per section: `data-density`, `data-center`, `data-glow` on `<canvas class="smoke">`.
- Logo geometry: `js/logo-shapes.js` (traced from the official logo).
