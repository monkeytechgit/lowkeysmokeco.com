#!/usr/bin/env python3
"""LowKey Smoke Co. — product catalog generator.

    python3 catalog-src/build.py            # rebuild everything from catalog-src/products.csv
    python3 catalog-src/build.py --images   # also re-encode every product photo

Writes:
  products/{slug}.html           one page per product (112)
  assets/img/products/*          optimised photos (from assets/img/product-images/)
  catalog.html                   <!-- CATALOG:BROWSER --> block (filterable grid) + item list JSON-LD
  index.html                     <!-- CATALOG:FEATURED --> block
  {department}.html              <!-- CATALOG:DEPT --> block on the six category pages
  sitemap-products.xml           product URLs + images
"""
import datetime as dt
import html
import json
import os
import re
import sys
import unicodedata
import urllib.parse
from collections import Counter, OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data import DEPTS, ROOT, load, slugify  # noqa: E402
from seo import fit_desc, fit_title  # noqa: E402
import links  # noqa: E402
import images  # noqa: E402
import reviews  # noqa: E402

BASE = "https://lowkeysmokeco.com/"
PHONE, PHONE_TEL = "816-600-2166", "+18166002166"
MAPS = "https://www.google.com/maps/dir/?api=1&destination=LowKey+Smoke+Co.%2C+602+Rte+291%2C+Lee%27s+Summit%2C+MO+64086"
OUT = os.path.join(ROOT, "products")
SPOTTED = "December 2026"
CSS_V, JS_V, SEARCH_V = "6", "3", "3"
NICOTINE = {"Vapes & E-Liquids", "Cigarillos & Wraps", "Cigars"}
FEATURED = [44, 92, 108, 74, 1, 11, 22, 24, 97, 46]  # homepage picks (catalog #)

esc = lambda s: html.escape(str(s), quote=True)  # noqa: E731

SOCIAL = '<div class="social"><a href="https://www.instagram.com/lowkeysmokeco/" target="_blank" rel="noopener" aria-label="LowKey Smoke Co. on Instagram"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.4" cy="6.6" r="1" fill="currentColor" stroke="none"/></svg></a><a href="https://www.facebook.com/profile.php?id=61596208957145" target="_blank" rel="noopener" aria-label="LowKey Smoke Co. on Facebook"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M13.5 21v-7.5h2.6l.4-3h-3V8.6c0-.9.3-1.5 1.6-1.5h1.6V4.4c-.3 0-1.2-.1-2.3-.1-2.3 0-3.9 1.4-3.9 4v2.2H7.9v3h2.6V21h3z"/></svg></a></div>'

ADDRESS = {"@type": "PostalAddress", "streetAddress": "602 Rte 291", "addressLocality": "Lee's Summit",
           "addressRegion": "MO", "postalCode": "64086", "addressCountry": "US"}
STORE_NODE = {
    "@type": "Store", "@id": BASE + "#store", "name": "LowKey Smoke Co.", "url": BASE,
    "telephone": "+1-816-600-2166", "image": BASE + "assets/img/storefront.jpg", "logo": BASE + "assets/logo.png",
    "address": ADDRESS, "geo": {"@type": "GeoCoordinates", "latitude": 38.9233, "longitude": -94.3616},
    "openingHoursSpecification": {"@type": "OpeningHoursSpecification",
        "dayOfWeek": ["https://schema.org/" + d for d in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]],
        "opens": "09:00", "closes": "21:00"},
    "sameAs": ["https://www.instagram.com/lowkeysmokeco/", "https://www.facebook.com/profile.php?id=61596208957145"],
}
DIMS = {}


# ----------------------------------------------------------------- helpers
def title_of(p):
    return p["name"]


def img_url(p, small=False):
    return f"assets/img/products/{p['slug']}{'-sm' if small else ''}"


def picture(p, pre="", small=True, eager=False):
    base = pre + img_url(p, small)
    w, h = DIMS[p["slug"] + ("-sm" if small else "")]
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    alt = f"{p['name']}" + (f" by {p['brand']}" if p["brand"] and p["brand"].split(" (")[0].lower() not in p["name"].lower() else "")
    return (f'<picture><source type="image/webp" srcset="{base}.webp"><img src="{base}.jpg" width="{w}" height="{h}" '
            f'alt="{esc(alt)}" {load} decoding="async"></picture>')


def first_sentence(s, limit=180):
    m = re.match(r"(.+?[.!?])(\s|$)", s)
    out = m.group(1) if m else s
    return out if len(out) <= limit else out[: limit - 1].rsplit(" ", 1)[0] + "…"


def meta_desc(p):
    lead = f"{p['name']}" + (f" ({p['variant']})" if p["variant"] and p["variant"].lower() not in p["name"].lower() else "")
    s = f"{lead} at LowKey Smoke Co. in Lee's Summit, MO. {first_sentence(p['desc'], 200)}"
    if len(s) < 115:  # thin descriptions: add what a local searcher needs to know
        s += f" {p['category']}, in store only. Call 816-600-2166 to check stock."
    return fit_desc(s)


def card(p, pre="", h="h3"):
    search = " ".join([p["name"], p["brand"], p["variant"], p["category"], p["dept_name"], p["sku"], p["desc"]]).lower()
    search = unicodedata.normalize("NFKD", search).encode("ascii", "ignore").decode()
    search = re.sub(r"[^a-z0-9]+", " ", search).strip()
    price = '<span class="pcard__ask">Ask in store</span>'
    badge = '<span class="pcard__badge" title="Product details verified against a brand or retailer listing">Verified</span>' if p["verified"] else ""
    sub = f'<span class="pcard__variant">{esc(p["variant"])}</span>' if p["variant"] and p["variant"].lower() not in p["name"].lower() else ""
    return f"""<li class="pcard" data-n="{p['n']}" data-name="{esc(p['name'].lower())}" data-brand="{esc(p['brand_slug'])}" data-brand-name="{esc((p['brand'] or 'zzz').lower())}" data-cat="{p['cat_slug']}" data-dept="{p['dept']}" data-verified="{int(p['verified'])}" data-search="{esc(search)}">
  <a class="pcard__link" href="{pre}products/{p['slug']}.html">
    <span class="pcard__media">{picture(p, pre)}</span>
    <span class="pcard__meta mono"><span>{esc(p['category'])}</span><span>#{p['n']:03d}</span></span>
    <{h} class="pcard__name">{esc(p['name'])}</{h}>
    <span class="pcard__brand">{esc(p['brand'] or 'Assorted')}</span>{sub}
    <span class="pcard__foot">{price}{badge}</span>
  </a>
</li>"""


def head(title, desc, canonical, image, image_alt, jsonld, pre="", og_type="website", active="catalog"):
    t, d = esc(title), esc(desc)
    return f"""<!DOCTYPE html>
<html lang="en-US" class="no-js">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t}</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{canonical}">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<meta name="geo.region" content="US-MO">
<meta name="geo.placename" content="Lee&#x27;s Summit">
<meta name="geo.position" content="38.9233;-94.3616">
<meta name="ICBM" content="38.9233, -94.3616">
<meta name="theme-color" content="#000000">
<meta name="format-detection" content="telephone=no">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="LowKey Smoke Co.">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{image}">
<meta property="og:image:alt" content="{esc(image_alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t}">
<meta name="twitter:description" content="{d}">
<meta name="twitter:image" content="{image}">
<link rel="icon" href="{pre}favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="192x192" href="{pre}assets/icon-192.png">
<link rel="apple-touch-icon" href="{pre}assets/apple-touch-icon.png">
<link rel="manifest" href="{pre}site.webmanifest">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@400;500;600;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{pre}css/styles.css?v=7">
<link rel="stylesheet" href="{pre}css/catalog.css?v={CSS_V}">
<script type="application/ld+json">
{json.dumps(jsonld, indent=2, ensure_ascii=False)}
</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="age" id="age" role="dialog" aria-modal="true" aria-labelledby="ageTitle" aria-describedby="ageDesc" data-nosnippet hidden>
  <div class="age__panel">
    <img class="age__logo" src="{pre}assets/logo-sm.png" alt="LowKey Smoke Co." width="197" height="132">
    <p class="mono">Age verification</p>
    <h2 id="ageTitle">Are you 21 or older?</h2>
    <p id="ageDesc">You must be 21+ to enter LowKey Smoke Co. Please confirm your age to continue.</p>
    <div class="age__actions">
      <button class="btn" id="ageYes" type="button">Yes, I’m 21+ <i>↗</i></button>
      <button class="age__no" id="ageNo" type="button">No, I’m under 21</button>
    </div>
    <p class="age__denied mono" id="ageDenied" hidden>Sorry — you must be 21 or older to visit.</p>
    <p class="age__fine">By entering you confirm you are of legal age in your state.</p>
  </div>
</div>
<div class="scanlines" aria-hidden="true"></div>
<header class="nav" id="nav">
  <a href="{pre}index.html" class="nav__logo" aria-label="LowKey Smoke Co. — home"><img src="{pre}assets/logo-sm.png" alt="LowKey Smoke Co." width="197" height="132"></a>
  <nav class="nav__links" id="navLinks" aria-label="Main">
    <a href="{pre}catalog.html"{' aria-current="true"' if active == "catalog" else ''}>Catalog</a><a href="{pre}blog/index.html">Blog</a><a href="{pre}about.html">About</a><a href="{pre}visit.html">Visit</a><a href="{pre}contact.html">Contact</a><a href="{pre}reviews.html"{' aria-current="page"' if active == "reviews" else ''}>Reviews</a>
    <div class="nav__mobile-extra">{SOCIAL}<a class="mono" href="tel:{PHONE_TEL}">{PHONE}</a></div>
  </nav>
  <div class="nav__right">{SOCIAL}<a class="nav__call mono" href="tel:{PHONE_TEL}">{PHONE}</a></div>
  <button class="nav__toggle" id="navToggle" type="button" aria-label="Open menu" aria-expanded="false" aria-controls="navLinks"><span></span><span></span></button>
</header>
<main id="main">
"""


def foot(pre=""):
    return f"""</main>
<footer class="footer">
  <div class="footer__grid">
    <div>
      <img class="footer__logo" src="{pre}assets/logo-sm.png" alt="LowKey Smoke Co." width="197" height="132" loading="lazy">
      <p class="footer__tag">Your Vibe. Your Style. Your Spot.</p>
      <p class="mono status" data-open-status style="margin-top:18px">Open every day · 9 AM–9 PM</p>
    </div>
    <div>
      <h3 class="mono">Visit</h3>
      <ul><li>602 Rte 291</li><li>Lee's Summit, MO 64086</li><li><a href="{esc(MAPS)}" target="_blank" rel="noopener">Get directions →</a></li></ul>
    </div>
    <div>
      <h3 class="mono">Hours &amp; phone</h3>
      <ul><li>Every day</li><li>9 AM – 9 PM</li><li><a href="tel:{PHONE_TEL}">{PHONE}</a></li></ul>
    </div>
    <div>
      <h3 class="mono">Explore</h3>
      <ul><li><a href="{pre}index.html">Home</a></li><li><a href="{pre}catalog.html">Catalog</a></li><li><a href="{pre}blog/index.html">Blog</a></li><li><a href="{pre}reviews.html">Reviews</a></li><li><a href="{pre}about.html">About</a></li><li><a href="{pre}visit.html">Visit</a></li><li><a href="{pre}contact.html">Contact</a></li></ul>
      {SOCIAL}
    </div>
  </div>
  <div class="footer__giant" aria-hidden="true">LowKey</div>
  <div class="footer__legal">
    <p>You must be 21 or older to purchase. This website is an informational catalog only — no online sales, ordering or shipping. Products, pricing and availability may change; call or visit the store for current information. Brand names and product images belong to their respective owners.</p>
    <p class="mono">© <span data-year>2026</span> LowKey Smoke Co. · Lee's Summit, MO</p>
  </div>
</footer>
<script src="{pre}js/smoke.js" defer></script>
<script src="{pre}js/main.js?v=5" defer></script>
<script src="{pre}js/search.js?v={SEARCH_V}" defer></script>
</body>
</html>
"""


# ----------------------------------------------------------------- product page
def image_note(p):
    t = p["image_type"]
    if t.startswith("Similar"):
        return "Representative image — the item in store may look different."
    if t.startswith("Shared"):
        return "Manufacturer image shared across this product line."
    return ""


def product_jsonld(p, url):
    img = BASE + img_url(p) + ".jpg"
    prod = {
        "@type": "Product", "@id": url + "#product", "name": p["name"], "url": url, "sku": p["sku"],
        "image": [img, BASE + img_url(p) + ".webp"], "description": p["desc"] or first_sentence(p["name"]),
        "category": p["category"],
    }
    if p["brand"]:
        prod["brand"] = {"@type": "Brand", "name": p["brand"].split(" (")[0]}
    if p["variant"]:
        prod["model"] = p["variant"]
    crumbs = [("Home", BASE), ("Catalog", BASE + "catalog.html"),
              (p["dept_name"], BASE + p["dept"] + ".html"), (p["name"], url)]
    return {"@context": "https://schema.org", "@graph": [
        STORE_NODE,
        {"@type": "WebSite", "@id": BASE + "#website", "url": BASE, "name": "LowKey Smoke Co.", "publisher": {"@id": BASE + "#store"}},
        {"@type": "ItemPage", "@id": url + "#webpage", "url": url, "name": f"{p['name']} | LowKey Smoke Co.",
         "description": meta_desc(p), "inLanguage": "en-US", "isPartOf": {"@id": BASE + "#website"},
         "breadcrumb": {"@id": url + "#breadcrumb"}, "mainEntity": {"@id": url + "#product"},
         "primaryImageOfPage": {"@type": "ImageObject", "contentUrl": img, "caption": p["name"]}},
        prod,
        {"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]},
    ]}


POSTS = []  # published blog posts, filled in main()


def guides_block(p, pre):
    """Links from a product to the published blog guides that cover it (internal linking)."""
    posts = links.related_posts(p, POSTS)
    if not posts:
        return ""
    items = "".join(f'<li><a href="{pre}blog/{q["slug"]}.html">{esc(q["title"])}</a><span>{esc(fit_desc(q.get("description", ""), 120))}</span></li>' for q in posts)
    return f'<div class="pdp-guides"><h3 class="pdp-h3">Guides &amp; how-tos</h3><ul>{items}</ul></div>'


def build_product(p, prods, by_n):
    pre = "../"
    url = f"{BASE}products/{p['slug']}.html"
    same = [q for q in prods if q["category"] == p["category"] and q["n"] != p["n"]]
    more = [q for q in prods if q["dept"] == p["dept"] and q["category"] != p["category"]]
    related = (same + more)[:4]
    prev_p = by_n.get(p["n"] - 1) or by_n[max(by_n)]
    next_p = by_n.get(p["n"] + 1) or by_n[min(by_n)]

    facts = OrderedDict()
    facts["Brand"] = f'<a href="{pre}catalog.html?brand={p["brand_slug"]}#browse">{esc(p["brand"])}</a>' if p["brand"] else "Assorted / ask in store"
    if p["variant"]:
        facts["Variant"] = esc(p["variant"])
    facts["Size / count"] = esc(p["size"]) if p["size"] else "Ask in store"
    facts["Category"] = f'<a href="{pre}catalog.html?cat={p["cat_slug"]}#browse">{esc(p["category"])}</a>'
    facts["Department"] = f'<a href="{pre}{p["dept"]}.html">{esc(p["dept_name"])}</a>'
    facts["Catalog #"] = f'<span class="mono">{p["sku"]}</span>'
    dl = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts.items())

    price = '<div class="pdp__price"><span class="pdp__amount pdp__amount--ask">Price in store</span><span class="mono">Call or visit for current pricing</span></div>'

    badges = ['<li class="is-ok">Verified product details</li>' if p["verified"] else '<li>Limited details · ask in store</li>',
              "<li>In-store only</li>", "<li>21+ with valid ID</li>"]
    chars = "".join(f"<li>{esc(c)}</li>" for c in p["chars"])
    chars_block = f'<h3 class="pdp-h3">Characteristics</h3><ul class="pdp-chars">{chars}</ul>' if chars else ""
    desc = esc(p["desc"]) if p["desc"] else "Ask our team for details about this item — call or stop by and we’ll take it out of the case for you."

    notes = []
    if p["source_url"]:
        d = re.match(r"https?://(?:www\.)?([^/]+)", p["source_url"])
        notes.append(f'Product information: <a href="{esc(p["source_url"])}" target="_blank" rel="noopener nofollow">{esc(d.group(1) if d else "source")} ↗</a>')
    note = image_note(p)
    if note:
        notes.append(note)
    notes.append(f"Spotted on our shelves in {SPOTTED}. Stock, packaging and pricing change — call {PHONE} to confirm before you visit.")
    warn = []
    if p["category"] in NICOTINE:
        warn.append('<p class="pdp-warn"><strong>WARNING:</strong> This product contains nicotine. Nicotine is an addictive chemical.</p>')
    if p["wellness"]:
        warn.append('<p class="pdp-fine">These statements have not been evaluated by the Food and Drug Administration. This product is not intended to diagnose, treat, cure or prevent any disease. Adults 21+ only; follow the label.</p>')
    if p["category"] == "Detox & Synthetic Urine":
        warn.append('<p class="pdp-fine">Sold as a novelty item. Follow the manufacturer’s instructions and all applicable laws.</p>')

    rel_cards = "".join(card(q, pre) for q in related)
    body = f"""<section class="pdp-top">
  <div class="wrap">
    <ol class="crumbs mono" aria-label="Breadcrumb"><li><a href="{pre}index.html">Home</a></li><li><a href="{pre}catalog.html">Catalog</a></li><li><a href="{pre}{p['dept']}.html">{esc(p['dept_name'])}</a></li><li><a href="{pre}catalog.html?cat={p['cat_slug']}#browse">{esc(p['category'])}</a></li><li aria-current="page">{esc(p['name'])}</li></ol>
    <div class="pdp">
      <figure class="pdp__media" data-zoom="{pre}{img_url(p)}.jpg" data-caption="{esc(p['name'])}">
        {picture(p, pre, small=False, eager=True)}
        {f'<figcaption class="mono">{esc(note)}</figcaption>' if note else ''}
      </figure>
      <div class="pdp__info">
        <p class="mono pdp__eyebrow"><a href="{pre}catalog.html?cat={p['cat_slug']}#browse">{esc(p['category'])}</a><span>{p['sku']}</span></p>
        <h1 class="pdp__title">{esc(p['name'])}</h1>
        {f'<p class="pdp__brand">by <a href="{pre}catalog.html?brand={p["brand_slug"]}#browse">{esc(p["brand"])}</a></p>' if p['brand'] else ''}
        <ul class="pdp__badges mono">{''.join(badges)}</ul>
        <p class="pdp__lead">{esc(first_sentence(p['desc'], 260)) if p['desc'] else 'Ask our team for current details on this item.'}</p>
        {price}
        <dl class="pdp__facts">{dl}</dl>
        <div class="pdp__ctas"><a class="btn" href="tel:{PHONE_TEL}">Call to check stock <i>↗</i></a><a class="btn-ghost" href="{esc(MAPS)}" target="_blank" rel="noopener">Directions →</a></div>
      </div>
    </div>
  </div>
</section>
<section class="band band--tight pdp-detail" aria-labelledby="details-title">
  <div class="wrap pdp-detail__grid">
    <div class="pdp-detail__main">
      <h2 class="pdp-h" id="details-title">Product <em>details</em></h2>
      <p class="pdp-desc">{desc}</p>
      {chars_block}
      {''.join(warn)}
      {guides_block(p, pre)}
      <p class="pdp-notes">{'<br>'.join(notes)}</p>
    </div>
    <aside class="pdp-side" aria-label="Visit LowKey Smoke Co.">
      <p class="mono">Find it in store</p>
      <p class="pdp-side__big">602 Rte 291<br>Lee’s Summit, MO 64086</p>
      <p class="mono status" data-open-status>Open every day · 9 AM–9 PM</p>
      <a class="pdp-side__phone" href="tel:{PHONE_TEL}">{PHONE}</a>
      <p class="pdp-side__fine">Catalog only — no online sales, ordering or shipping. Bring a valid photo ID; you must be 21+.</p>
    </aside>
  </div>
</section>
<section class="band band--tight" aria-labelledby="related-title" style="padding-top:0">
  <div class="wrap">
    <div class="pdp-rel__head"><h2 class="pdp-h" id="related-title">More in <em>{esc(p['category'] if same else p['dept_name'])}</em></h2><a class="btn-ghost" href="{pre}catalog.html?cat={p['cat_slug']}#browse">See all →</a></div>
    <ul class="pcards pcards--4">{rel_cards}</ul>
    <nav class="pdp-pager mono" aria-label="Product navigation"><a href="{prev_p['slug']}.html" rel="prev"><span>← Previous</span>{esc(prev_p['name'])}</a><a href="{pre}catalog.html#browse"><span>All products</span>Catalog</a><a href="{next_p['slug']}.html" rel="next"><span>Next →</span>{esc(next_p['name'])}</a></nav>
  </div>
</section>
"""
    n = p["name"]
    title = fit_title(f"{n} | {p['category']} in Lee's Summit | LowKey", f"{n} in Lee's Summit | LowKey Smoke Co.",
                      f"{n} in Lee's Summit | LowKey", f"{n} | LowKey Smoke Co.", f"{n} | LowKey", n)
    page = head(title, meta_desc(p), url, BASE + img_url(p) + ".jpg", p["name"], product_jsonld(p, url), pre, "product") + body + foot(pre)
    open(os.path.join(OUT, p["slug"] + ".html"), "w", encoding="utf-8").write(page)


# ----------------------------------------------------------------- catalog browser
def facet_list(name, items, legend, hidden_attr=None):
    rows = ""
    for value, label, count, extra in items:
        rows += (f'<li{extra}><label class="cf-check"><input type="checkbox" name="{name}" value="{esc(value)}">'
                 f'<span class="cf-box" aria-hidden="true"></span><span class="cf-label">{esc(label)}</span>'
                 f'<span class="cf-count mono" data-count="{esc(value)}">{count}</span></label></li>')
    return f'<fieldset class="cf-group"><legend class="mono">{legend}</legend><ul class="cf-list" data-facet="{name}">{rows}</ul></fieldset>'


def browser(prods):
    cats = OrderedDict()
    for p in sorted(prods, key=lambda p: (list(DEPTS).index(p["dept"]), p["category"])):
        cats.setdefault(p["cat_slug"], [p["category"], p["dept"], 0])[2] += 1
    brands = Counter((p["brand_slug"], p["brand"] or "Assorted / unbranded") for p in prods)
    dept_counts = Counter(p["dept"] for p in prods)

    dept_btns = f'<label class="cf-radio"><input type="radio" name="dept" value="" checked><span>All <b class="mono" data-count-dept="">{len(prods)}</b></span></label>'
    for k, v in DEPTS.items():
        dept_btns += f'<label class="cf-radio"><input type="radio" name="dept" value="{k}"><span>{esc(v)} <b class="mono" data-count-dept="{k}">{dept_counts[k]}</b></span></label>'

    cat_items = [(k, v[0], v[2], f' data-dept="{v[1]}"') for k, v in cats.items()]
    brand_items = [(k[0], k[1], c, "") for k, c in sorted(brands.items(), key=lambda kv: (kv[0][0] == "unbranded", kv[0][1].lower()))]
    cards = "\n".join(card(p) for p in prods)
    verified = sum(p["verified"] for p in prods)
    return f"""<!-- CATALOG:BROWSER -->
<section class="cbrowse" id="browse" aria-labelledby="browse-title">
  <div class="cbrowse__head">
    <div><ol class="crumbs mono" aria-label="Breadcrumb"><li><a href="index.html">Home</a></li><li aria-current="page">Catalog</li></ol>
    <h1 class="cbrowse__title" id="browse-title">Product <em>catalog</em><span class="h1-sub">Smoke shop products in Lee's Summit, MO</span></h1></div>
    <p class="cbrowse__sub">Spotted on our shelves in {SPOTTED}. Stock changes — call to confirm.</p>
  </div>
  <div class="cbrowse__layout">
    <form class="cfilters" id="cFilters" role="search" aria-label="Filter products" data-open="false">
      <div class="cfilters__top"><p class="mono">Filters</p><button class="cfilters__close" type="button" id="cClose" aria-label="Close filters">✕</button></div>
      <label class="cf-search"><span class="sr-only">Search products</span><input type="search" name="q" id="cSearch" placeholder="Search name, brand, flavor…" autocomplete="off"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M20 20l-4-4" stroke="currentColor" stroke-width="1.6"/></svg></label>
      <fieldset class="cf-group"><legend class="mono">Department</legend><div class="cf-depts">{dept_btns}</div></fieldset>
      {facet_list("cat", cat_items, "Category")}
      <fieldset class="cf-group"><legend class="mono">Brand</legend><label class="cf-search cf-search--mini"><span class="sr-only">Find a brand</span><input type="search" id="cBrandFind" placeholder="Find a brand…" autocomplete="off"></label><ul class="cf-list cf-list--scroll" data-facet="brand">{"".join(f'<li data-label="{esc(l.lower())}"><label class="cf-check"><input type="checkbox" name="brand" value="{esc(v)}"><span class="cf-box" aria-hidden="true"></span><span class="cf-label">{esc(l)}</span><span class="cf-count mono" data-count="{esc(v)}">{c}</span></label></li>' for v, l, c, _ in brand_items)}</ul></fieldset>
      <fieldset class="cf-group"><legend class="mono">Details</legend><ul class="cf-list">
        <li><label class="cf-check"><input type="checkbox" name="verified" value="1"><span class="cf-box" aria-hidden="true"></span><span class="cf-label">Verified product details</span><span class="cf-count mono" data-count-flag="verified">{verified}</span></label></li>
      </ul></fieldset>
      <button class="cfilters__reset btn-ghost" type="reset" id="cReset">Clear all filters</button>
      <button class="btn cfilters__apply" type="button" id="cApply">Show <span data-result-count>{len(prods)}</span> products</button>
    </form>
    <div class="cresults">
      <div class="ctoolbar">
        <button class="ctoolbar__filters mono" type="button" id="cOpen" aria-controls="cFilters" aria-expanded="false">Filters <b id="cActiveCount" hidden></b></button>
        <p class="ctoolbar__count" id="cCount" aria-live="polite"><b data-result-count>{len(prods)}</b> of {len(prods)} products</p>
        <label class="ctoolbar__sort"><span class="mono">Sort</span><select id="cSort" name="sort" form="cFilters">
          <option value="featured">Catalog order</option><option value="az">Name A–Z</option><option value="za">Name Z–A</option><option value="brand">Brand A–Z</option><option value="cat">Category</option>
        </select></label>
      </div>
      <ul class="cactive" id="cActive" aria-label="Active filters"></ul>
      <ul class="pcards" id="cGrid">
{cards}
      </ul>
      <div class="cempty" id="cEmpty" hidden><p class="mono">No matches</p><p>Nothing matches those filters. Try fewer filters — or call <a href="tel:{PHONE_TEL}">{PHONE}</a>; we may have it in store.</p><button class="btn-ghost" type="button" data-reset>Clear all filters →</button></div>
    </div>
  </div>
</section>
<script type="application/ld+json">
{json.dumps({"@context": "https://schema.org", "@type": "ItemList", "@id": BASE + "catalog.html#products", "name": "LowKey Smoke Co. product catalog", "numberOfItems": len(prods), "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{BASE}products/{p['slug']}.html", "name": p["name"], "image": BASE + img_url(p, True) + ".jpg"} for i, p in enumerate(prods)]}, ensure_ascii=False)}
</script>
<!-- /CATALOG:BROWSER -->"""


def replace_block(path, marker, block):
    src = open(path, encoding="utf-8").read()
    pat = re.compile(rf"<!-- {marker} -->.*?<!-- /{marker} -->", re.S)
    if not pat.search(src):
        print(f"  ! {os.path.basename(path)}: marker {marker} missing")
        return src
    src = pat.sub(lambda m: block, src)
    if "css/catalog.css" not in src:
        src = src.replace('<link rel="stylesheet" href="css/styles.css?v=7">', f'<link rel="stylesheet" href="css/styles.css?v=7">\n<link rel="stylesheet" href="css/catalog.css?v={CSS_V}">', 1)
    src = re.sub(r'css/catalog\.css\?v=\d+', f"css/catalog.css?v={CSS_V}", src)
    open(path, "w", encoding="utf-8").write(src)
    return src


def build_home(prods, by_n):
    picks = [by_n[n] for n in FEATURED if n in by_n][:8]
    cats = OrderedDict()
    for p in sorted(prods, key=lambda p: list(DEPTS).index(p["dept"])):
        cats.setdefault(p["cat_slug"], [p["category"], 0])[1] += 1
    chips = "".join(f'<li><a href="catalog.html?cat={k}#browse">{esc(v[0])} <span class="mono">{v[1]}</span></a></li>' for k, v in cats.items())
    block = f"""<!-- CATALOG:FEATURED -->
<section class="band band--tight" id="featured-products" aria-labelledby="featured-title">
  <div class="band__head">
    <div><p class="mono" style="color:var(--gold);margin-bottom:14px">On our shelves now · {len(prods)} products</p>
    <h2 class="h2 reveal" id="featured-title">Featured <em>products</em></h2></div>
    <a class="btn-ghost reveal" href="catalog.html#browse">All {len(prods)} products →</a>
  </div>
  <div class="wrap">
    <ul class="pcards pcards--4">{"".join(card(p) for p in picks)}</ul>
    <ul class="cchips" aria-label="Shop by category">{chips}</ul>
  </div>
</section>
<!-- /CATALOG:FEATURED -->"""
    replace_block(os.path.join(ROOT, "index.html"), "CATALOG:FEATURED", block)


def build_depts(prods):
    for dept, label in DEPTS.items():
        items = [p for p in prods if p["dept"] == dept]
        cats = OrderedDict()
        for p in items:
            cats.setdefault(p["cat_slug"], [p["category"], 0])[1] += 1
        chips = "".join(f'<li><a href="catalog.html?cat={k}#browse">{esc(v[0])} <span class="mono">{v[1]}</span></a></li>' for k, v in cats.items())
        block = f"""<!-- CATALOG:DEPT -->
<section class="band band--tight" id="in-store-products" aria-labelledby="dept-products-title">
  <div class="wrap">
    <div class="pdp-rel__head"><div><p class="mono" style="color:var(--gold);margin-bottom:14px">Spotted in store · {SPOTTED}</p><h2 class="h2 category-heading" id="dept-products-title">{esc(label)} <em>in stock</em></h2></div><a class="btn-ghost" href="catalog.html?dept={dept}#browse">Filter all {len(items)} →</a></div>
    <ul class="cchips" aria-label="Categories in {esc(label)}">{chips}</ul>
    <ul class="pcards">{"".join(card(p) for p in items)}</ul>
  </div>
</section>
<script type="application/ld+json">
{json.dumps({"@context": "https://schema.org", "@type": "ItemList", "@id": f"{BASE}{dept}.html#products", "name": f"{label} at LowKey Smoke Co., Lee's Summit", "numberOfItems": len(items), "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{BASE}products/{p['slug']}.html", "name": p["name"], "image": BASE + img_url(p, True) + ".jpg"} for i, p in enumerate(items)]}, ensure_ascii=False)}
</script>
<!-- /CATALOG:DEPT -->"""
        replace_block(os.path.join(ROOT, f"{dept}.html"), "CATALOG:DEPT", block)


def build_sitemap(prods):
    today = dt.date.today().isoformat()
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    for p in prods:
        out += ["  <url>", f"    <loc>{BASE}products/{p['slug']}.html</loc>", f"    <lastmod>{today}</lastmod>",
                "    <changefreq>monthly</changefreq>", "    <priority>0.6</priority>",
                "    <image:image>", f"      <image:loc>{BASE}{img_url(p)}.jpg</image:loc>",
                f"      <image:title>{esc(p['name'])}</image:title>",
                f"      <image:caption>{esc(p['name'])} at LowKey Smoke Co., Lee's Summit, MO</image:caption>",
                "    </image:image>", "  </url>"]
    out.append("</urlset>")
    open(os.path.join(ROOT, "sitemap-products.xml"), "w", encoding="utf-8").write("\n".join(out) + "\n")
    robots = os.path.join(ROOT, "robots.txt")
    r = open(robots).read()
    if "sitemap-products.xml" not in r:
        open(robots, "w").write(r.rstrip("\n") + f"\nSitemap: {BASE}sitemap-products.xml\n")


# ----------------------------------------------------------------- navbar search index
STOP = set("the a an and or of for with to in on at by from per is are be as it its this that these those into your our you we "
           "listed listing listings retailer retailers official page online store shelf brand line product products sold sells "
           "approx about each one two also more most other than which their there have has was were not only can".split())


def norm_words(s):
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return [w for w in re.split(r"[^a-z0-9]+", s) if w]


def build_search_data(prods):
    items = []
    for p in prods:
        words = []
        for w in norm_words(" ".join([p["desc"]] + p["chars"])):
            if len(w) > 2 and w not in STOP and not w.isdigit() and w not in words:
                words.append(w)
        items.append({"n": p["n"], "name": p["name"], "brand": p["brand"], "variant": p["variant"],
                      "cat": p["cat_slug"], "dept": p["dept"], "url": f"products/{p['slug']}.html",
                      "img": img_url(p, True) + ".webp", "k": " ".join(words[:60])})
    cats = OrderedDict()
    for p in sorted(prods, key=lambda p: (list(DEPTS).index(p["dept"]), p["category"])):
        c = cats.setdefault(p["cat_slug"], {"slug": p["cat_slug"], "name": p["category"], "dept": p["dept"], "count": 0})
        c["count"] += 1
    brands = Counter(p["brand"] for p in prods if p["brand"])
    data = {"products": items, "cats": list(cats.values()),
            "depts": [{"slug": k, "name": v} for k, v in DEPTS.items()],
            "brands": [{"name": b, "slug": slugify(b), "count": c} for b, c in sorted(brands.items())],
            "pages": [{"t": "Visit · hours & directions", "u": "visit.html", "k": "visit hours open directions address map location route 291"},
                      {"t": "Contact us", "u": "contact.html", "k": "contact phone call email message question"},
                      {"t": "Customer reviews", "u": "reviews.html", "k": "reviews rating testimonials google stars feedback"},
                      {"t": "Blog & guides", "u": "blog/index.html", "k": "blog news guides articles law regulation how to"},
                      {"t": "About LowKey", "u": "about.html", "k": "about story who we are team"}]}
    js = "/* generated by catalog-src/build.py — do not edit */\nwindow.LK_SEARCH = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    open(os.path.join(ROOT, "js", "search-data.js"), "w", encoding="utf-8").write(js)


# ----------------------------------------------------------------- reviews
STARS = '<span class="stars" aria-label="5 out of 5 stars">★★★★★</span>'


def review_card(r, tag="li"):
    initial = esc((re.sub(r"[^A-Za-z]", "", r["name"]) or "?")[0].upper())
    guide = '<span class="rev__guide mono">Local Guide</span>' if r["guide"] else ""
    return (f'<{tag} class="rev"><div class="rev__top">{STARS}<span class="rev__src mono">Google</span></div>'
            f'<p class="rev__text">{esc(r["text"])}</p>'
            f'<div class="rev__who"><span class="rev__av" aria-hidden="true">{initial}</span><span><b>{esc(r["name"])}</b>'
            f'<span class="rev__meta mono">{esc(r["date"])}{" · " if guide else ""}{guide}</span></span></div></{tag}>')


def rating_summary(n):
    if reviews.GOOGLE_RATING and reviews.GOOGLE_TOTAL:
        return f"{reviews.GOOGLE_RATING:.1f}", f"{reviews.GOOGLE_TOTAL} Google reviews"
    return "5.0", f"{n} five-star Google reviews"


def build_reviews():
    revs = sorted(reviews.load(), key=lambda r: (r["sort"], -r["i"]), reverse=True)
    n = len(revs)
    score, label = rating_summary(n)
    url = BASE + "reviews.html"
    ld = {"@context": "https://schema.org", "@graph": [STORE_NODE,
          {"@type": "WebPage", "@id": url + "#webpage", "url": url, "name": "Customer Reviews | LowKey Smoke Co.",
           "inLanguage": "en-US", "about": {"@id": BASE + "#store"}},
          {"@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE},
              {"@type": "ListItem", "position": 2, "name": "Reviews", "item": url}]}]}
    desc = f"Read {n} five-star Google reviews of LowKey Smoke Co. in Lee's Summit, MO — friendly staff, great selection and rewards. Leave your own review."
    body = f"""<section class="rhero">
  <div class="wrap">
    <ol class="crumbs mono" aria-label="Breadcrumb"><li><a href="index.html">Home</a></li><li aria-current="page">Reviews</li></ol>
    <div class="rhero__grid">
      <div><h1 class="h2">Customer <em>reviews</em><span class="h1-sub">LowKey Smoke Co. · Lee's Summit, MO</span></h1>
      <p class="rhero__lead">Real reviews from our customers on Google. Thank you for shopping local — tell us how we did.</p>
      <div class="ctas"><a class="btn" href="{esc(reviews.REVIEW_URL)}" target="_blank" rel="noopener">Leave your review <i>↗</i></a><a class="btn-ghost" href="visit.html">Visit the store →</a></div></div>
      <div class="rscore"><span class="rscore__num">{score}</span>{STARS}<span class="mono">{esc(label)}</span></div>
    </div>
  </div>
</section>
<section class="band band--tight" aria-label="All reviews" style="padding-top:20px">
  <div class="wrap">
    <ul class="revs revs--all" id="revList">{"".join(review_card(r) for r in revs)}</ul>
    <div class="revs__more"><button class="btn-ghost" type="button" id="revMore" hidden>Show more reviews ↓</button></div>
  </div>
</section>
<script>
(function(){{var l=document.getElementById('revList'),b=document.getElementById('revMore');if(!l||!b)return;var items=[].slice.call(l.children),step=24,shown=step;
function draw(){{items.forEach(function(el,i){{el.hidden=i>=shown;}});b.hidden=shown>=items.length;b.textContent='Show more reviews ('+(items.length-Math.min(shown,items.length))+' left) ↓';}}
b.addEventListener('click',function(){{shown+=step;draw();}});draw();}})();
</script>
"""
    page = head(f"{n} Five-Star Reviews | LowKey Smoke Co. Lee's Summit", desc, url, BASE + "assets/img/store-interior.jpg",
                "Inside LowKey Smoke Co.", ld, "", "website", active="reviews") + body + foot("")
    open(os.path.join(ROOT, "reviews.html"), "w", encoding="utf-8").write(page)

    # homepage: hero badge + reviews strip
    home = os.path.join(ROOT, "index.html")
    badge = f"""<!-- REVIEWS:HERO --><a class="hero__rating" href="reviews.html"><span class="hero__rating-num">{score}</span>{STARS}<span class="mono">{esc(label)} →</span></a><!-- /REVIEWS:HERO -->"""
    strip = f"""<!-- REVIEWS:HOME -->
<section class="band band--tight" id="reviews" aria-labelledby="reviews-title">
  <div class="band__head">
    <div><p class="mono" style="color:var(--gold);margin-bottom:14px">{score} ★ · {esc(label)}</p>
    <h2 class="h2" id="reviews-title">What customers <em>say</em></h2></div>
    <div class="ctas" style="margin-top:0"><a class="btn" href="{esc(reviews.REVIEW_URL)}" target="_blank" rel="noopener">Leave your review <i>↗</i></a><a class="btn-ghost" href="reviews.html">All {n} reviews →</a></div>
  </div>
  <div class="wrap"><ul class="revs revs--home">{"".join(review_card(r) for r in revs[:9])}</ul></div>
</section>
<!-- /REVIEWS:HOME -->"""
    for marker, block in (("REVIEWS:HERO", badge), ("REVIEWS:HOME", strip)):
        replace_block(home, marker, block)
    return n


def build_llms(prods):
    """llms.txt: a plain-text map of the site for AI search engines, rebuilt with the catalog."""
    B = BASE
    cats = Counter(p["category"] for p in prods)
    out = ["# LowKey Smoke Co.", "",
           "> Specialty smoke shop and vape shop at 602 Rte 291, Lee's Summit, MO 64086 (Valle Vista Shopping Center, 291 Hwy & Chipman Rd). "
           "Open every day 9 AM–9 PM Central. Phone 816-600-2166. Adults 21+ only, valid photo ID required. In-store shopping only: "
           "the website is an informational catalog with no online sales, ordering or shipping, and no prices are published.", "",
           "Serves Lee's Summit, Blue Springs, Independence, Raytown, Greenwood and the greater Kansas City area.", "",
           "## Store", "",
           f"- [Home]({B}): overview, featured products and customer reviews",
           f"- [Visit]({B}visit.html): address, hours, directions and visit FAQ",
           f"- [Contact]({B}contact.html): phone and social profiles",
           f"- [About]({B}about.html): story, mission and values",
           f"- [Reviews]({B}reviews.html): five-star Google reviews from customers", "",
           "## Catalog", "",
           f"- [Product catalog]({B}catalog.html): {len(prods)} products spotted in store, filterable by department, category and brand"]
    out += [f"- [{label}]({B}{d}.html): {sum(p['dept'] == d for p in prods)} products" for d, label in DEPTS.items()]
    out += ["", "Categories: " + ", ".join(f"{c} ({n})" for c, n in cats.most_common()), "",
            "## Guides and news", "", f"- [Blog]({B}blog/): smoke shop news, regulation updates and how-to guides"]
    out += [f"- [{q['title']}]({B}blog/{q['slug']}.html)" for q in sorted(POSTS, key=lambda x: x["date"], reverse=True)[:25]]
    out += ["", "## Optional", "", f"- [Product sitemap]({B}sitemap-products.xml)", f"- [Blog sitemap]({B}sitemap-blog.xml)",
            f"- [Blog feed]({B}blog/feed.xml)", ""]
    open(os.path.join(ROOT, "llms.txt"), "w", encoding="utf-8").write("\n".join(out))


def main():
    prods = load()
    POSTS[:] = links.load_posts()
    DIMS.update(images.run(prods, force="--images" in sys.argv))
    by_n = {p["n"]: p for p in prods}
    os.makedirs(OUT, exist_ok=True)
    live = {p["slug"] + ".html" for p in prods}
    for f in os.listdir(OUT):
        if f.endswith(".html") and f not in live:
            os.remove(os.path.join(OUT, f))
    for p in prods:
        build_product(p, prods, by_n)
    replace_block(os.path.join(ROOT, "catalog.html"), "CATALOG:BROWSER", browser(prods))
    build_home(prods, by_n)
    build_depts(prods)
    build_sitemap(prods)
    build_search_data(prods)
    build_llms(prods)
    nrev = build_reviews()
    print(f'{nrev} reviews · search index written')
    print(f"{len(prods)} product pages · catalog, home, {len(DEPTS)} department pages and sitemap-products.xml updated")


if __name__ == "__main__":
    main()
