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

## Blog
- Articles live in `blog-src/posts/*.md` (front matter + Markdown). The `date:` field controls publishing: posts dated in the future are **not** built.
- Build: `python3 blog-src/build.py` → writes `blog/`, `assets/blog/`, `blog/feed.xml`, `sitemap-blog.xml` and the "From the blog" block on `index.html`.
- **Publishing schedule:** 30 articles live on 2026-12-06, then one every Mon/Wed/Fri until 2027-03-31. Re-run the build (and upload) on those days — or set up a scheduled build on your host.
- Preview everything (do **not** upload): `python3 blog-src/build.py --all`, then run the normal build again before uploading.
- Images: free-license photos from Wikimedia Commons, credited under each article; choices are cached in `blog-src/images.json`. To change one, add `image_file: File:Exact name.jpg` to the post and rebuild.
- Links between articles to posts that are not yet published render as plain text automatically.
- Front matter keys: `title, description, category (news|vapes|glass|rolling|accessories|guides), date, image_query, image_fallback, image_file, image_alt, keywords, ask, takeaways, faq (Q | A), sources (Label | URL)`.
- In Google Search Console, submit both `sitemap.xml` and `sitemap-blog.xml`.

## Product catalog

The 112-product catalog is generated from `catalog-src/products.csv` and the photos in `assets/img/product-images/`.

```
python3 catalog-src/build.py            # rebuild after editing the CSV
python3 catalog-src/build.py --images   # also re-encode every photo
```

It writes:
- `products/{slug}.html`: one page per product.
- `assets/img/products/`: optimised WebP and JPG photos at 1000 px and 480 px.
- The `<!-- CATALOG:… -->` blocks in `catalog.html`, `index.html` and the six department pages.
- `sitemap-products.xml`, which is already listed in `robots.txt`.

To add a product:
1. Add a row to the CSV, with its photo filename in *Local Image File*, then rebuild.
2. Short names, brands and variants for messy rows are overridden in `catalog-src/data.py` (`NAME`, `BRAND`, `VARIANT`). The category-to-department mapping is in `CAT_DEPT`.

Filters (search, department, category, brand, verified details, sort) run in `js/catalog.js`. They are saved in the URL, so links like `catalog.html?cat=cigars#browse` or `catalog.html?brand=raw` work.

The original photos in `assets/img/product-images/` are only the source for the build. The site uses `assets/img/products/`.

**No prices are published.** `catalog-src/data.py` ignores the CSV price column and drops any description sentence or bullet that quotes a price (`PRICE` regex). Product pages say "Price in store" instead.

## Build order and SEO

Run the blog first, then the catalog. Product pages link to published guides, and the catalog build reads which posts are live:

```
python3 blog-src/build.py && python3 catalog-src/build.py
```

Run both every Monday, Wednesday and Friday so new posts go live and get linked.

- `catalog-src/seo.py`: `fit_title()` and `fit_desc()` keep every `<title>` within 60 characters and every description within about 155.
  - A blog post whose headline is too long gets a `seo_title:` line in its front matter.
- `catalog-src/links.py`: internal links between the blog and the catalog.
  - Blog posts end with a "Find it at LowKey" product block.
  - Product pages list "Guides & how-tos".
  - Matching uses a fixed product vocabulary (`VOCAB`).
- `llms.txt`: a plain-text site map for AI search engines, rebuilt by the catalog build.
- `visit.html`: has a visible FAQ with `FAQPage` markup. Edit both together.
- `sitemap.xml`: maintained by hand. Update `<lastmod>` when a main page changes.
