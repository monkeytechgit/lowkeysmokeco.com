#!/usr/bin/env python3
"""
LowKey Smoke Co. — blog builder.

  python3 blog-src/build.py            # build posts whose date is today or earlier
  python3 blog-src/build.py --all      # preview every post, including scheduled ones (do not upload)
  python3 blog-src/build.py --date 2027-01-15   # build as if it were that day

Posts live in blog-src/posts/*.md (front matter + Markdown).
Images come from Wikimedia Commons (free licenses only) and are cached in
blog-src/images.json; credits are printed under every image.
Output: blog/*.html, blog/feed.xml, assets/blog/*, sitemap-blog.xml
"""
import datetime as dt, html, json, math, os, re, subprocess, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "blog-src")
POSTS_DIR = os.path.join(SRC, "posts")
OUT = os.path.join(ROOT, "blog")
IMG_OUT = os.path.join(ROOT, "assets", "blog")
CACHE = os.path.join(SRC, "images.json")
BASE = "https://lowkeysmokeco.com/"
UA = "LowKeyBlogBuilder/1.0 (static site generator; contact via site)"
PHONE, PHONE_TEL = "816-600-2166", "+18166002166"
MAPS = "https://www.google.com/maps/dir/?api=1&destination=LowKey+Smoke+Co.%2C+602+Rte+291%2C+Lee%27s+Summit%2C+MO+64086"

CATS = {
    "news":        ("News & Regulation", "Regulation, enforcement and industry news that changes what lands on smoke shop shelves in Missouri and across the US."),
    "vapes":       ("Vapes & Devices", "Practical guides to disposables, pods, batteries and coils — written for adults 21+ who want their device to work right."),
    "glass":       ("Glassware", "How to choose, clean, size and protect glass pipes, water pipes and glass accessories."),
    "rolling":     ("Rolling", "Papers, cones, wraps, tips, trays and techniques for a better roll."),
    "accessories": ("Accessories & Lighters", "Grinders, storage, lighters, cleaning supplies and humidor basics."),
    "guides":      ("Shop Guides", "Shopping smarter at a smoke shop in Lee's Summit and the Kansas City area."),
}
SHOP = {  # category -> (page, label, ask-topic)
    "news": ("catalog.html", "Browse the catalog", "current availability"),
    "vapes": ("vape-products.html", "Vape products", "vapes, pods or devices"),
    "glass": ("glassware.html", "Glassware", "glassware"),
    "rolling": ("rolling-essentials.html", "Rolling essentials", "rolling essentials"),
    "accessories": ("smoking-accessories.html", "Smoking accessories", "accessories"),
    "guides": ("catalog.html", "Browse the catalog", "a product"),
}
OK_LICENSES = re.compile(r"^(CC0|Public domain|PD|CC BY(-SA)? \d\.\d|CC BY(-SA)? \d\.\d [A-Za-z\-]+|CC BY(-SA)?( \d\.\d)?)", re.I)
BAD_LICENSES = re.compile(r"NC|ND|GFDL|fair use|non-free", re.I)

esc = lambda s: html.escape(s, quote=True)

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "catalog-src"))
from seo import fit_desc, fit_title  # noqa: E402
import links  # noqa: E402
from data import load as load_products  # noqa: E402

PRODUCTS = []  # catalog products, loaded in main() for the "Find it at LowKey" block


def _img_size(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        return (480, 480)


def shop_block(p):
    """Products from the catalog that match the post (internal links blog -> product pages)."""
    picks = links.related_products(p, PRODUCTS)
    if len(picks) < 2:
        return ""
    lis = []
    for q in picks:
        base = f"../assets/img/products/{q['slug']}-sm"
        w, h = _img_size(os.path.join(ROOT, "assets", "img", "products", q["slug"] + "-sm.jpg"))
        lis.append(f'<li><a href="../products/{q["slug"]}.html"><span class="post-shop__img"><picture><source type="image/webp" srcset="{base}.webp">'
                   f'<img src="{base}.jpg" width="{w}" height="{h}" alt="{esc(q["name"])}" loading="lazy" decoding="async"></picture></span>'
                   f'<span class="post-shop__cat">{esc(q["category"])}</span><span class="post-shop__name">{esc(q["name"])}</span></a></li>')
    return f"""<section class="band band--tight" aria-labelledby="shop-title">
  <div class="wrap">
    <h2 class="h2 category-heading" id="shop-title">Find it at <em>LowKey</em></h2>
    <p class="post-shop__lead">Spotted on our shelves in Lee’s Summit. Ask in store or call {PHONE} to check stock.</p>
    <ul class="post-shop">{"".join(lis)}</ul>
  </div>
</section>
"""

# search-facing titles and descriptions for the topic listings
TOPIC_SEO = {
    "news": ("Smoke Shop & Vape Regulation News | LowKey Smoke Co.",
             "FDA, DEA and Missouri rules that change what smoke shops can sell — vape enforcement, hemp THC limits, kratom and nicotine news, explained for Lee's Summit shoppers."),
    "vapes": ("Vape Guides: Disposables, Pods & Batteries | LowKey",
              "Fix a disposable that won't hit, pick the right pod or 510 battery and travel with a vape — practical guides from LowKey Smoke Co. in Lee's Summit, MO."),
    "glass": ("Glass Pipe & Water Pipe Guides | LowKey Smoke Co.",
              "How to choose, size, clean and protect glass pipes, water pipes, ash catchers and percolators — guides from LowKey Smoke Co. in Lee's Summit, MO."),
    "rolling": ("Rolling Papers, Cones & Wraps Guides | LowKey Smoke Co.",
                "Papers vs. cones, hemp vs. tobacco wraps, tips, trays and rolling technique — practical guides from LowKey Smoke Co. in Lee's Summit, MO."),
    "accessories": ("Grinder, Lighter & Accessory Guides | LowKey Smoke Co.",
                    "Grinders, torch lighters, storage, cleaning supplies and humidor basics — how to pick and care for them, from LowKey Smoke Co. in Lee's Summit, MO."),
    "guides": ("Smoke Shop Guides for Lee's Summit & KC | LowKey",
               "Etiquette, ID rules, what to ask before you buy and how to check stock — shopping guides for smoke shops in Lee's Summit and the Kansas City area."),
}


# ----------------------------------------------------------------- parsing
def parse_post(path):
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.S)
    if not m:
        sys.exit(f"Missing front matter: {path}")
    meta, key = {}, None
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        if line.startswith("- ") and key:
            meta.setdefault(key, []).append(line[2:].strip())
        else:
            key, _, val = line.partition(":")
            key, val = key.strip(), val.strip()
            meta[key] = val if val else []
    meta["slug"] = os.path.splitext(os.path.basename(path))[0]
    meta["body"] = m.group(2).strip()
    for req in ("title", "description", "category", "date", "image_query"):
        if not meta.get(req):
            sys.exit(f"{path}: missing '{req}'")
    if meta["category"] not in CATS:
        sys.exit(f"{path}: unknown category {meta['category']}")
    meta["date_obj"] = dt.date.fromisoformat(meta["date"])
    return meta


def inline(t):
    t = esc(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    def link(m):
        text, url = m.group(1), html.unescape(m.group(2))
        ext = url.startswith("http") and not url.startswith(BASE)
        return f'<a href="{esc(url)}"' + (' target="_blank" rel="noopener"' if ext else "") + f">{text}</a>"
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, t)


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def md(body):
    """Small Markdown subset: ## / ###, paragraphs, - lists, 1. lists, > callouts, | tables."""
    out, toc, buf, lst, table = [], [], [], None, []

    def flush():
        nonlocal buf, lst, table
        if buf:
            out.append("<p>" + inline(" ".join(buf)) + "</p>"); buf = []
        if lst:
            tag, items = lst
            out.append(f"<{tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{tag}>"); lst = None
        if table:
            rows = [[c.strip() for c in r.strip("|").split("|")] for r in table if not re.match(r"^\|?\s*:?-", r)]
            h = "".join(f"<th scope=\"col\">{inline(c)}</th>" for c in rows[0])
            b = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
            out.append(f'<div class="post-table"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'); table = []

    for line in body.splitlines():
        s = line.rstrip()
        if not s.strip():
            flush(); continue
        if s.startswith("|"):
            if buf or lst: flush()
            table.append(s); continue
        if table: flush()
        if s.startswith("## "):
            flush(); t = s[3:].strip(); i = slugify(t); toc.append((i, t))
            out.append(f'<h2 id="{i}">{inline(t)}</h2>'); continue
        if s.startswith("### "):
            flush(); out.append(f"<h3>{inline(s[4:].strip())}</h3>"); continue
        if s.startswith("> "):
            flush(); out.append(f'<aside class="post-callout"><p>{inline(s[2:])}</p></aside>'); continue
        mm = re.match(r"^(- |\d+\. )(.*)", s)
        if mm:
            if buf: flush()
            tag = "ul" if mm.group(1) == "- " else "ol"
            if lst and lst[0] != tag: flush()
            if not lst: lst = (tag, [])
            lst[1].append(mm.group(2)); continue
        if lst and line.startswith("  "):
            lst[1][-1] += " " + s.strip(); continue
        if lst: flush()
        buf.append(s.strip())
    flush()
    return out, toc


# ----------------------------------------------------------------- images
def fetch(url, timeout=60):
    """GET with polite pacing and retries (Wikimedia rate-limits bursts)."""
    import time, urllib.error
    for attempt in range(6):
        time.sleep(1.2 + attempt * attempt * 4)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 5:
                raise
            print(f"    rate-limited, retrying ({attempt + 1})")


def api(params):
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({**params, "format": "json"})
    return json.loads(fetch(url, 30))


def strip_tags(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def image_info(pages):
    res = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata", {})
        lic = strip_tags(em.get("LicenseShortName", {}).get("value", ""))
        mime = ii.get("mime", "")
        if mime not in ("image/jpeg", "image/png") or not lic or BAD_LICENSES.search(lic) or not OK_LICENSES.match(lic):
            continue
        if ii.get("width", 0) < 900 or ii.get("width", 0) < ii.get("height", 1) * 1.05:
            continue  # need a reasonably large landscape image
        res.append({
            "file": p["title"],
            "page": ii.get("descriptionurl"),
            "thumb": ii.get("thumburl"),
            "artist": strip_tags(em.get("Artist", {}).get("value", "")) or "Unknown author",
            "license": lic,
            "license_url": em.get("LicenseUrl", {}).get("value", ""),
            "desc": strip_tags(em.get("ImageDescription", {}).get("value", ""))[:240],
        })
    return res


def find_image(query, used, file_override=None):
    common = {"prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1280}
    if file_override:
        data = api({"action": "query", "titles": file_override, **common})
    else:
        data = api({"action": "query", "generator": "search", "gsrnamespace": 6,
                    "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": 30, **common})
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    for c in image_info(pages):
        if c["file"] not in used:
            return c
    return None


def fetch_images(posts, refresh=False):
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    os.makedirs(IMG_OUT, exist_ok=True)
    used = {v["file"] for k, v in cache.items() if v}
    for p in posts:
        slug = p["slug"]
        jpg = os.path.join(IMG_OUT, slug + ".jpg")
        wanted = p.get("image_file") or None
        if wanted == "none":
            cache[slug] = None; p["img"] = None; continue
        if slug in cache and cache[slug] and (not wanted or cache[slug]["file"] == wanted) and not refresh and os.path.exists(jpg):
            p["img"] = cache[slug]; continue
        if slug in cache and cache[slug]:
            used.discard(cache[slug]["file"])
        info = None
        for q in [p["image_query"]] + p.get("image_fallback", []):
            try:
                info = find_image(q, used, wanted)
            except Exception as e:
                print(f"  ! Commons lookup failed for {slug}: {e}")
            if info or wanted:
                break
        if not info:
            print(f"  ! no free image for {slug} ({p['image_query']}) — using store photo")
            cache[slug] = None; p["img"] = None; continue
        tmp = jpg + ".src"
        try:
            data = fetch(info["thumb"])
        except Exception as e:
            print(f"  ! download failed for {slug}: {e} — will retry next build")
            p["img"] = None; continue
        with open(tmp, "wb") as f:
            f.write(data)
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "78", "-Z", "1280", tmp, "--out", jpg], check=True, capture_output=True)
        os.remove(tmp)
        subprocess.run(["sips", "-Z", "720", jpg, "--out", os.path.join(IMG_OUT, slug + "-sm.jpg")], check=True, capture_output=True)
        for src, dst in ((jpg, slug + ".webp"), (os.path.join(IMG_OUT, slug + "-sm.jpg"), slug + "-sm.webp")):
            subprocess.run(["cwebp", "-quiet", "-q", "74", src, "-o", os.path.join(IMG_OUT, dst)], check=False, capture_output=True)
        w, h = [int(x) for x in re.findall(r"pixel(?:Width|Height): (\d+)", subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", jpg], capture_output=True, text=True).stdout)]
        info.update({"w": w, "h": h})
        cache[slug] = info; used.add(info["file"]); p["img"] = info
        print(f"  + {slug}: {info['file']} ({info['license']})")
        json.dump(cache, open(CACHE, "w"), indent=1, ensure_ascii=False)
    json.dump(cache, open(CACHE, "w"), indent=1, ensure_ascii=False)


# ----------------------------------------------------------------- templates
SOCIAL = '<div class="social"><a href="https://www.instagram.com/lowkeysmokeco/" target="_blank" rel="noopener" aria-label="LowKey Smoke Co. on Instagram"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.4" cy="6.6" r="1" fill="currentColor" stroke="none"/></svg></a><a href="https://www.facebook.com/profile.php?id=61596208957145" target="_blank" rel="noopener" aria-label="LowKey Smoke Co. on Facebook"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M13.5 21v-7.5h2.6l.4-3h-3V8.6c0-.9.3-1.5 1.6-1.5h1.6V4.4c-.3 0-1.2-.1-2.3-.1-2.3 0-3.9 1.4-3.9 4v2.2H7.9v3h2.6V21h3z"/></svg></a></div>'

STORE_NODE = {
    "@type": "Store", "@id": BASE + "#store", "name": "LowKey Smoke Co.", "url": BASE,
    "telephone": "+1-816-600-2166", "image": BASE + "assets/img/storefront.jpg", "logo": BASE + "assets/logo.png",
    "address": {"@type": "PostalAddress", "streetAddress": "602 Rte 291", "addressLocality": "Lee's Summit",
                "addressRegion": "MO", "postalCode": "64086", "addressCountry": "US"},
    "geo": {"@type": "GeoCoordinates", "latitude": 38.9233, "longitude": -94.3616},
    "openingHoursSpecification": {"@type": "OpeningHoursSpecification",
        "dayOfWeek": ["https://schema.org/" + d for d in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]],
        "opens": "09:00", "closes": "21:00"},
    "sameAs": ["https://www.instagram.com/lowkeysmokeco/", "https://www.facebook.com/profile.php?id=61596208957145"],
}


def head(title, desc, canonical, image, image_alt, jsonld, og_type="website", extra=""):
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
{extra}<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t}">
<meta name="twitter:description" content="{d}">
<meta name="twitter:image" content="{image}">
<link rel="alternate" type="application/rss+xml" title="LowKey Smoke Co. Blog" href="{BASE}blog/feed.xml">
<link rel="icon" href="../favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="192x192" href="../assets/icon-192.png">
<link rel="apple-touch-icon" href="../assets/apple-touch-icon.png">
<link rel="manifest" href="../site.webmanifest">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@400;500;600;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../css/styles.css?v=7">
<link rel="stylesheet" href="../css/blog.css?v=4">
<script type="application/ld+json">
{json.dumps(jsonld, indent=2, ensure_ascii=False)}
</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="age" id="age" role="dialog" aria-modal="true" aria-labelledby="ageTitle" aria-describedby="ageDesc" data-nosnippet hidden>
  <div class="age__panel">
    <img class="age__logo" src="../assets/logo-sm.png" alt="LowKey Smoke Co." width="197" height="132">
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
  <a href="../index.html" class="nav__logo" aria-label="LowKey Smoke Co. — home"><img src="../assets/logo-sm.png" alt="LowKey Smoke Co." width="197" height="132"></a>
  <nav class="nav__links" id="navLinks" aria-label="Main">
    <a href="../catalog.html">Catalog</a><a href="index.html" aria-current="true">Blog</a><a href="../about.html">About</a><a href="../visit.html">Visit</a><a href="../contact.html">Contact</a><a href="../reviews.html">Reviews</a>
    <div class="nav__mobile-extra">{SOCIAL}<a class="mono" href="tel:{PHONE_TEL}">{PHONE}</a></div>
  </nav>
  <div class="nav__right">{SOCIAL}<a class="nav__call mono" href="tel:{PHONE_TEL}">{PHONE}</a></div>
  <button class="nav__toggle" id="navToggle" type="button" aria-label="Open menu" aria-expanded="false" aria-controls="navLinks"><span></span><span></span></button>
</header>
<main id="main">
"""


FOOT = f"""</main>
<footer class="footer">
  <div class="footer__grid">
    <div>
      <img class="footer__logo" src="../assets/logo-sm.png" alt="LowKey Smoke Co." width="197" height="132" loading="lazy">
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
      <ul><li><a href="../index.html">Home</a></li><li><a href="../catalog.html">Catalog</a></li><li><a href="index.html">Blog</a></li><li><a href="../reviews.html">Reviews</a></li><li><a href="../about.html">About</a></li><li><a href="../visit.html">Visit</a></li><li><a href="../contact.html">Contact</a></li></ul>
      {SOCIAL}
    </div>
  </div>
  <div class="footer__giant" aria-hidden="true">LowKey</div>
  <div class="footer__legal">
    <p>You must be 21 or older to purchase. This website is an informational catalog only — no online sales, ordering or shipping. Products, pricing and availability may change; call or visit the store for current information. Blog articles are general information, not legal or medical advice.</p>
    <p class="mono">© <span data-year>2026</span> LowKey Smoke Co. · Lee's Summit, MO</p>
  </div>
</footer>
<script src="../js/smoke.js" defer></script>
<script src="../js/main.js?v=5" defer></script>
<script src="../js/search.js?v=3" defer></script>
</body>
</html>
"""


def fmt_date(d):
    return d.strftime("%B %-d, %Y")


LOAD = {True: 'fetchpriority="high"', False: 'loading="lazy"'}
CUR = ' aria-current="page"'


STORE_PHOTO = {  # category -> (file, w, h, alt) — real photos of the store, used when no free web image fits
    "news": ("storefront", 1342, 1382, "LowKey Smoke Co. storefront on Route 291 in Lee’s Summit, MO"),
    "vapes": ("vape-wall", 1600, 1184, "Vape wall at LowKey Smoke Co. in Lee’s Summit, MO"),
    "glass": ("cat-glassware", 774, 690, "Glassware display cases at LowKey Smoke Co. in Lee’s Summit, MO"),
    "rolling": ("cat-rolling", 1090, 620, "Rolling essentials wall at LowKey Smoke Co. in Lee’s Summit, MO"),
    "accessories": ("cat-accessories", 770, 1010, "Smoking accessories case at LowKey Smoke Co. in Lee’s Summit, MO"),
    "guides": ("store-interior", 1600, 1197, "Inside LowKey Smoke Co. in Lee’s Summit, MO"),
}


def store_photo_url(p):
    return f"{BASE}assets/img/{STORE_PHOTO[p['category']][0]}.jpg"


def picture(p, cls="", eager=False, small=False):
    img = p.get("img")
    if not img:
        f, w, h, alt = STORE_PHOTO[p["category"]]
        return f'<picture class="{cls}"><source type="image/webp" srcset="../assets/img/{f}.webp"><img src="../assets/img/{f}.jpg" width="{w}" height="{h}" alt="{alt}" {LOAD[eager]} decoding="async"></picture>'
    s = p["slug"] + ("-sm" if small else "")
    w, h = (img["w"], img["h"]) if not small else (720, round(720 * img["h"] / img["w"]))
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    return (f'<picture class="{cls}"><source type="image/webp" srcset="../assets/blog/{s}.webp">'
            f'<img src="../assets/blog/{s}.jpg" width="{w}" height="{h}" alt="{esc(p.get("image_alt") or p["title"])}" {load} decoding="async"></picture>')


def credit(p):
    img = p.get("img")
    if not img:
        return '<p class="post-credit mono">Photo: LowKey Smoke Co.</p>'
    lic = f'<a href="{esc(img["license_url"])}" target="_blank" rel="noopener license">{esc(img["license"])}</a>' if img.get("license_url") else esc(img["license"])
    name = img["file"].replace("File:", "")
    return (f'<p class="post-credit mono">Image: <a href="{esc(img["page"])}" target="_blank" rel="noopener">{esc(name)}</a>'
            f' by {esc(img["artist"][:80])} · {lic} · via Wikimedia Commons</p>')


def card(p, h="h3"):
    c = CATS[p["category"]][0]
    return f"""<article class="post-card">
  <a class="post-card__link" href="{p['slug']}.html">
    {picture(p, 'post-card__img', small=True)}
    <p class="post-card__meta mono"><span>{esc(c)}</span><time datetime="{p['date']}">{fmt_date(p['date_obj'])}</time></p>
    <{h} class="post-card__title">{esc(p['title'])}</{h}>
    <p class="post-card__desc">{esc(p['description'])}</p>
  </a>
</article>"""


def cta_inline(p):
    page, label, topic = SHOP[p["category"]]
    return f"""<aside class="post-cta-inline" aria-label="Ask LowKey Smoke Co.">
  <p class="mono">Ask before you drive over</p>
  <p class="post-cta-inline__text">Want to know what is on the shelf today at our Lee’s Summit store? Give us a call and the team will check for you.</p>
  <div class="ctas"><a class="btn" href="tel:{PHONE_TEL}">Call {PHONE} <i>↗</i></a><a class="btn-ghost" href="../visit.html">Get directions →</a></div>
</aside>"""


def cta_end(p):
    page, label, topic = SHOP[p["category"]]
    return f"""<section class="band band--tight post-cta" aria-labelledby="cta-title">
  <canvas class="smoke" data-density=".7" data-center=".5" data-glow=".45" data-seed="7" aria-hidden="true"></canvas>
  <div class="wrap post-cta__inner">
    <div>
      <p class="mono">LowKey Smoke Co. · Lee’s Summit, MO</p>
      <h2 class="h2" id="cta-title">See it <em>in person</em></h2>
      <p class="post-cta__lead">We are at 602 Rte 291 in Lee’s Summit, open every day from 9 AM to 9 PM. Ask the team to compare options side by side, check fit and compatibility, or confirm what is in stock before you make the trip. Adults 21+ only — bring a valid ID.</p>
    </div>
    <div class="post-cta__actions">
      <a class="btn" href="{esc(MAPS)}" target="_blank" rel="noopener">Get directions <i>↗</i></a>
      <a class="btn-ghost" href="tel:{PHONE_TEL}">Call {PHONE}</a>
      <a class="btn-ghost" href="../visit.html">Plan your visit →</a>
      <a class="btn-ghost" href="../{page}">{esc(label)}</a>
    </div>
  </div>
</section>"""


# ----------------------------------------------------------------- pages
LIVE, ALL = set(), set()


def unlink_unpublished(block, slug):
    """Links to scheduled posts become plain text until those posts go live; unknown slugs are reported."""
    def fix(m):
        target = m.group(1)
        if target.startswith("topic-") or target == "index":
            return m.group(0)
        if target not in ALL:
            print(f"  ! {slug}: link to missing article '{target}.html'")
            return m.group(2)
        return m.group(0) if target in LIVE else m.group(2)
    return re.sub(r'<a href="([a-z0-9-]+)\.html">(.*?)</a>', fix, block)


def build_post(p, related):
    url = f"{BASE}blog/{p['slug']}.html"
    img_url = f"{BASE}assets/blog/{p['slug']}.jpg" if p.get("img") else store_photo_url(p)
    blocks, toc = md(p["body"])
    blocks = [unlink_unpublished(b, p["slug"]) for b in blocks]
    words = len(re.sub(r"<[^>]+>", " ", " ".join(blocks)).split())
    minutes = max(3, math.ceil(words / 230))
    # mid-article CTA after the 2nd H2 section
    h2_idx = [i for i, b in enumerate(blocks) if b.startswith("<h2")]
    if len(h2_idx) >= 3:
        blocks.insert(h2_idx[2], cta_inline(p))
    else:
        blocks.append(cta_inline(p))
    cat_name = CATS[p["category"]][0]
    faqs = [f.split(" | ", 1) for f in p.get("faq", []) if " | " in f]
    sources = [s.split(" | ", 1) for s in p.get("sources", []) if " | " in s]
    takeaways = p.get("takeaways", [])
    keywords = [k.strip() for k in (p.get("keywords") or "").split(",") if k.strip()]
    image_node = {"@type": "ImageObject", "@id": img_url + "#image", "url": img_url, "contentUrl": img_url,
                  "caption": (p.get("image_alt") or p["title"]) if p.get("img") else STORE_PHOTO[p["category"]][3]}
    if p.get("img"):
        image_node.update({"width": p["img"]["w"], "height": p["img"]["h"], "creditText": p["img"]["artist"][:120],
                           "license": p["img"]["license_url"] or p["img"]["page"], "acquireLicensePage": p["img"]["page"],
                           "copyrightNotice": p["img"]["artist"][:120]})
    article = {
        "@type": "NewsArticle" if p["category"] == "news" else "BlogPosting",
        "@id": url + "#article", "headline": p["title"][:110], "description": p["description"],
        "image": {"@id": img_url + "#image"}, "datePublished": p["date"] + "T09:00:00-06:00",
        "dateModified": (p.get("updated") or p["date"]) + "T09:00:00-06:00",
        "author": {"@type": "Organization", "name": "LowKey Smoke Co. Team", "url": BASE + "about.html"},
        "publisher": {"@id": BASE + "#store"}, "mainEntityOfPage": {"@id": url},
        "articleSection": cat_name, "wordCount": words, "inLanguage": "en-US",
        "isAccessibleForFree": True, "about": {"@id": BASE + "#store"},
        "contentLocation": {"@type": "Place", "name": "Lee's Summit, Missouri"},
    }
    if keywords: article["keywords"] = keywords
    if sources: article["citation"] = [{"@type": "CreativeWork", "name": n, "url": u} for n, u in sources]
    graph = [
        STORE_NODE,
        {"@type": "WebPage", "@id": url, "url": url, "name": p["title"], "isPartOf": {"@id": BASE + "#website"},
         "primaryImageOfPage": {"@id": img_url + "#image"}, "breadcrumb": {"@id": url + "#breadcrumb"}, "inLanguage": "en-US"},
        {"@type": "WebSite", "@id": BASE + "#website", "url": BASE, "name": "LowKey Smoke Co.", "publisher": {"@id": BASE + "#store"}},
        article, image_node,
        {"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE},
            {"@type": "ListItem", "position": 2, "name": "Blog", "item": BASE + "blog/"},
            {"@type": "ListItem", "position": 3, "name": cat_name, "item": f"{BASE}blog/topic-{p['category']}.html"},
            {"@type": "ListItem", "position": 4, "name": p["title"], "item": url}]},
    ]
    extra = (f'<meta property="article:published_time" content="{p["date"]}T09:00:00-06:00">\n'
             f'<meta property="article:section" content="{esc(cat_name)}">\n' +
             "".join(f'<meta property="article:tag" content="{esc(k)}">\n' for k in keywords[:6]))
    h = head(fit_title(p.get("seo_title"), p["title"] + " | LowKey Smoke Co.", p["title"] + " | LowKey", p["title"]), fit_desc(p["description"]), url, img_url, (p.get("image_alt") or p["title"]) if p.get("img") else STORE_PHOTO[p["category"]][3],
             {"@context": "https://schema.org", "@graph": graph}, "article", extra)
    toc_html = ""
    if len(toc) >= 3:
        toc_html = '<nav class="post-toc" aria-label="In this article"><p class="mono">In this article</p><ol>' + \
                   "".join(f'<li><a href="#{i}">{inline(t)}</a></li>' for i, t in toc) + "</ol></nav>"
    take_html = ""
    if takeaways:
        take_html = '<aside class="post-takeaways"><p class="mono">Quick take</p><ul>' + "".join(f"<li>{inline(t)}</li>" for t in takeaways) + "</ul></aside>"
    faq_html = ""
    if faqs:
        faq_html = '<section class="post-faq" aria-labelledby="faq-title"><h2 id="faq-title">Frequently asked questions</h2>' + \
                   "".join(f"<details><summary>{inline(q)}</summary><p>{inline(a)}</p></details>" for q, a in faqs) + "</section>"
    src_html = ""
    if sources:
        src_html = '<section class="post-sources" aria-labelledby="src-title"><h2 id="src-title" class="mono">Sources</h2><ol>' + \
                   "".join(f'<li><a href="{esc(u)}" target="_blank" rel="noopener">{esc(n)}</a></li>' for n, u in sources) + \
                   f"</ol><p>Last reviewed {fmt_date(dt.date.fromisoformat(p.get('updated') or p['date']))}. Laws and enforcement change quickly — check the official source before relying on any date or rule.</p></section>"
    rel_html = "".join(card(r) for r in related)
    page, label, _ = SHOP[p["category"]]
    body = f"""<article class="post" itemscope>
<section class="phero phero--category post-hero">
  <canvas class="smoke" data-density=".9" data-center=".55" data-glow=".5" data-seed="{len(p['slug'])}" aria-hidden="true"></canvas>
  <div class="phero__photo">{picture(p, '', eager=True)}</div>
  <div class="phero__inner wrap">
    <ol class="crumbs mono" aria-label="Breadcrumb">
      <li><a href="../index.html">Home</a></li>
      <li><a href="index.html">Blog</a></li>
      <li><a href="topic-{p['category']}.html">{esc(cat_name)}</a></li>
    </ol>
    <h1 class="post-title">{esc(p['title'])}</h1>
    <p class="phero__lead">{esc(p['description'])}</p>
    <p class="post-meta mono"><time datetime="{p['date']}">{fmt_date(p['date_obj'])}</time><span>{minutes} min read</span><span>By the LowKey team</span></p>
  </div>
</section>
<div class="band band--tight post-wrap">
  <div class="wrap post-grid">
    <div class="post-body">
      {take_html}
      {"".join(blocks)}
      {faq_html}
      {src_html}
      {credit(p)}
      <p class="post-disclaimer">For adults 21 and older. This article is general information about products and regulations, not legal or medical advice. LowKey Smoke Co. does not sell online; availability changes, so call {PHONE} before visiting.</p>
    </div>
    <aside class="post-side">
      {toc_html}
      <div class="post-side__box">
        <p class="mono">Visit LowKey</p>
        <p><strong>602 Rte 291</strong><br>Lee’s Summit, MO 64086<br>Open daily · 9 AM–9 PM</p>
        <p class="mono status" data-open-status>Open every day · 9 AM–9 PM</p>
        <div class="post-side__btns"><a class="btn" href="tel:{PHONE_TEL}">Call {PHONE}</a><a class="btn-ghost" href="{esc(MAPS)}" target="_blank" rel="noopener">Directions</a><a class="btn-ghost" href="../{page}">{esc(label)}</a></div>
      </div>
    </aside>
  </div>
</div>
</article>
{cta_end(p)}
{shop_block(p)}<section class="band band--tight" aria-labelledby="related-title">
  <div class="wrap">
    <h2 class="h2 category-heading" id="related-title">Keep <em>reading</em></h2>
    <div class="post-cards">{rel_html}</div>
    <ul class="category-links" style="margin-top:36px"><li><a href="index.html">All articles</a></li><li><a href="topic-{p['category']}.html">More {esc(cat_name)}</a></li><li><a href="../{page}">{esc(label)} at LowKey</a></li></ul>
  </div>
</section>
"""
    open(os.path.join(OUT, p["slug"] + ".html"), "w", encoding="utf-8").write(h + body + FOOT)
    return words


def chips(active):
    a = '<nav class="blog-chips" aria-label="Blog topics">'
    a += f'<a href="index.html"{CUR if active is None else ""}>All</a>'
    for k, (n, _) in CATS.items():
        a += f'<a href="topic-{k}.html"{CUR if active == k else ""}>{esc(n)}</a>'
    return a + "</nav>"


def build_listing(posts, cat=None):
    if cat:
        name, desc = CATS[cat]
        fname, title = f"topic-{cat}.html", TOPIC_SEO[cat][0]
        h1 = f"{esc(name)}<span class=\"h1-sub\">{esc(TOPIC_SEO[cat][0].split(' | ')[0])}</span>"
        lead = desc
    else:
        fname, title = "index.html", "Smoke Shop News, Vape & Glass Guides | LowKey Smoke Co. Blog"
        h1 = "The LowKey <em>Blog</em>"
        lead = "Smoke shop news, regulation updates and hands-on guides to vapes, glassware, rolling and accessories — from the team at LowKey Smoke Co. in Lee’s Summit, MO."
    url = BASE + "blog/" + ("" if fname == "index.html" else fname)
    lst = [p for p in posts if not cat or p["category"] == cat]
    hero_img = lst[0] if lst else None
    img_url = f"{BASE}assets/blog/{hero_img['slug']}.jpg" if hero_img and hero_img.get("img") else BASE + "assets/img/store-interior.jpg"
    graph = [STORE_NODE,
             {"@type": "CollectionPage" if cat else "Blog", "@id": url, "url": url, "name": title, "description": lead,
              "inLanguage": "en-US", "publisher": {"@id": BASE + "#store"},
              "blogPost" if not cat else "hasPart": [{"@type": "NewsArticle" if p["category"] == "news" else "BlogPosting", "@id": f"{BASE}blog/{p['slug']}.html#article",
                                                     "headline": p["title"], "url": f"{BASE}blog/{p['slug']}.html", "datePublished": p["date"],
                                                     "image": f"{BASE}assets/blog/{p['slug']}.jpg" if p.get("img") else None} for p in lst[:40]]},
             {"@type": "BreadcrumbList", "itemListElement": [
                 {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE},
                 {"@type": "ListItem", "position": 2, "name": "Blog", "item": BASE + "blog/"}] +
                 ([{"@type": "ListItem", "position": 3, "name": CATS[cat][0], "item": url}] if cat else [])}]
    h = head(title, fit_desc(TOPIC_SEO[cat][1] if cat else lead), url, img_url, "LowKey Smoke Co. blog", {"@context": "https://schema.org", "@graph": graph})
    featured = ""
    rest = lst
    if not cat and lst:
        f = lst[0]; rest = lst[1:]
        featured = f"""<article class="post-feature">
  <a href="{f['slug']}.html" class="post-feature__link">
    {picture(f, 'post-feature__img')}
    <div class="post-feature__body">
      <p class="mono">Latest · {esc(CATS[f['category']][0])} · <time datetime="{f['date']}">{fmt_date(f['date_obj'])}</time></p>
      <h2 class="post-feature__title">{esc(f['title'])}</h2>
      <p>{esc(f['description'])}</p>
      <span class="btn">Read the article <i>↗</i></span>
    </div>
  </a>
</article>"""
    body = f"""<section class="phero phero--category">
  <canvas class="smoke" data-density=".9" data-center=".55" data-glow=".5" data-seed="21" aria-hidden="true"></canvas>
  <div class="phero__photo"><picture><source type="image/webp" srcset="../assets/img/store-interior.webp"><img src="../assets/img/store-interior.jpg" width="1600" height="1197" alt="" fetchpriority="high" decoding="async"></picture></div>
  <div class="phero__inner wrap">
    <ol class="crumbs mono" aria-label="Breadcrumb"><li><a href="../index.html">Home</a></li><li>{'<a href="index.html">Blog</a>' if cat else 'Blog'}</li>{f'<li aria-current="page">{esc(CATS[cat][0])}</li>' if cat else ''}</ol>
    <h1>{h1}</h1>
    <p class="phero__lead">{esc(lead)}</p>
  </div>
</section>
<section class="band band--tight">
  <div class="wrap">
    {chips(cat)}
    {featured}
    <div class="post-cards">{"".join(card(p, "h2") for p in rest)}</div>
  </div>
</section>
<section class="band band--tight post-cta" aria-labelledby="cta-title">
  <div class="wrap post-cta__inner">
    <div>
      <p class="mono">Questions about a product?</p>
      <h2 class="h2" id="cta-title">Ask the <em>team</em></h2>
      <p class="post-cta__lead">We do not sell online, but we are happy to check what is in stock at 602 Rte 291 in Lee’s Summit. Open daily, 9 AM–9 PM. Adults 21+.</p>
    </div>
    <div class="post-cta__actions">
      <a class="btn" href="tel:{PHONE_TEL}">Call {PHONE} <i>↗</i></a>
      <a class="btn-ghost" href="{esc(MAPS)}" target="_blank" rel="noopener">Get directions</a>
      <a class="btn-ghost" href="../visit.html">Plan your visit →</a>
    </div>
  </div>
</section>
"""
    open(os.path.join(OUT, fname), "w", encoding="utf-8").write(h + body + FOOT)


def build_feed(posts):
    items = "".join(f"""
  <item>
    <title>{esc(p['title'])}</title>
    <link>{BASE}blog/{p['slug']}.html</link>
    <guid isPermaLink="true">{BASE}blog/{p['slug']}.html</guid>
    <pubDate>{dt.datetime.combine(p['date_obj'], dt.time(15)).strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate>
    <category>{esc(CATS[p['category']][0])}</category>
    <description>{esc(p['description'])}</description>{f'''
    <enclosure url="{BASE}assets/blog/{p['slug']}.jpg" type="image/jpeg" length="0"/>''' if p.get('img') else ''}
  </item>""" for p in posts[:30])
    open(os.path.join(OUT, "feed.xml"), "w", encoding="utf-8").write(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>LowKey Smoke Co. Blog</title>
  <link>{BASE}blog/</link>
  <atom:link href="{BASE}blog/feed.xml" rel="self" type="application/rss+xml"/>
  <description>Smoke shop news and guides from LowKey Smoke Co. in Lee's Summit, MO.</description>
  <language>en-us</language>{items}
</channel>
</rss>
""")


def build_sitemap(posts, today):
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
           '        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    latest = max((p["date"] for p in posts), default=today.isoformat())
    out += ["  <url>", f"    <loc>{BASE}blog/</loc>", f"    <lastmod>{latest}</lastmod>", "    <changefreq>daily</changefreq>", "    <priority>0.8</priority>", "  </url>"]
    for k in CATS:
        ps = [p for p in posts if p["category"] == k]
        if ps:
            out += ["  <url>", f"    <loc>{BASE}blog/topic-{k}.html</loc>", f"    <lastmod>{ps[0]['date']}</lastmod>", "    <changefreq>weekly</changefreq>", "    <priority>0.6</priority>", "  </url>"]
    for p in posts:
        out += ["  <url>", f"    <loc>{BASE}blog/{p['slug']}.html</loc>", f"    <lastmod>{p.get('updated') or p['date']}</lastmod>",
                "    <changefreq>monthly</changefreq>", f"    <priority>{'0.7' if p['category'] == 'news' else '0.6'}</priority>"]
        out += ["    <image:image>", f"      <image:loc>{BASE}assets/blog/{p['slug']}.jpg</image:loc>" if p.get("img") else f"      <image:loc>{store_photo_url(p)}</image:loc>", "    </image:image>"]
        out.append("  </url>")
    out.append("</urlset>")
    open(os.path.join(ROOT, "sitemap-blog.xml"), "w").write("\n".join(out) + "\n")


def build_home_latest(posts):
    """Fill the <!-- BLOG:LATEST --> block on the homepage with the three newest articles."""
    home = os.path.join(ROOT, "index.html")
    src = open(home, encoding="utf-8").read()
    if "<!-- BLOG:LATEST -->" not in src:
        return
    cards = ""
    for p in posts[:3]:
        c = card(p).replace('href="', 'href="blog/', 1).replace("../assets/", "assets/")
        cards += c
    block = f"""<!-- BLOG:LATEST -->
<section class="band band--tight" aria-labelledby="blog-latest-title">
  <div class="wrap">
    <h2 class="h2" id="blog-latest-title">From the <em>blog</em></h2>
    <div class="post-cards">{cards}</div>
    <ul class="category-links" style="margin-top:36px"><li><a href="blog/index.html">All articles</a></li><li><a href="blog/topic-news.html">News &amp; regulation</a></li></ul>
  </div>
</section>
<!-- /BLOG:LATEST -->"""
    src = re.sub(r"<!-- BLOG:LATEST -->.*?<!-- /BLOG:LATEST -->", lambda m: block, src, flags=re.S)
    open(home, "w", encoding="utf-8").write(src)


def main():
    args = sys.argv[1:]
    today = dt.date.today()
    if "--date" in args:
        today = dt.date.fromisoformat(args[args.index("--date") + 1])
    show_all = "--all" in args
    allp = [parse_post(os.path.join(POSTS_DIR, f)) for f in sorted(os.listdir(POSTS_DIR)) if f.endswith(".md")]
    posts = [p for p in allp if show_all or p["date_obj"] <= today]
    PRODUCTS[:] = load_products()
    posts.sort(key=lambda p: (p["date_obj"], p.get("order", "0")), reverse=True)
    print(f"{len(posts)} of {len(allp)} posts published as of {today}{' (preview: all)' if show_all else ''}")
    fetch_images(allp if "--fetch-all" in args else posts, refresh="--refresh-images" in args)
    os.makedirs(OUT, exist_ok=True)
    live = {p["slug"] for p in posts}
    LIVE.update(live); ALL.update(p["slug"] for p in allp)
    for f in os.listdir(OUT):  # remove pages for posts no longer published
        if f.endswith(".html") and not f.startswith("topic-") and f != "index.html" and f[:-5] not in live:
            os.remove(os.path.join(OUT, f))
    total = 0
    for p in posts:
        same = [q for q in posts if q is not p and q["category"] == p["category"]]
        other = [q for q in posts if q is not p and q["category"] != p["category"]]
        related = (same[:2] + other[:1]) if len(same) >= 2 else (same + other)[:3]
        total += build_post(p, related)
    build_listing(posts)
    for k in CATS:
        build_listing(posts, k)
    build_feed(posts)
    build_sitemap(posts, today)
    if not show_all:
        build_home_latest(posts)
    print(f"Built {len(posts)} articles, {total:,} words. Next scheduled:",
          ", ".join(f"{p['date']} {p['slug']}" for p in sorted([p for p in allp if p['slug'] not in live], key=lambda p: p['date_obj'])[:3]) or "none")


if __name__ == "__main__":
    main()
