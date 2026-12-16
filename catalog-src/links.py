"""Internal linking between blog posts and catalog products.

related_products(post, prods)  -> products to feature at the end of a blog post
related_posts(product, posts)  -> published guides to link from a product page
load_posts()                   -> published posts (front matter only), read from blog-src/posts
                                  and kept only if blog/<slug>.html exists and the date has passed

Matching is plain keyword overlap (name, category, department, brand vs. post title,
keywords and SEO title) plus a bonus when the post's topic matches the product's department.
"""
import datetime as dt
import hashlib
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS_DIR = os.path.join(ROOT, "blog-src", "posts")

# blog topic <-> catalog department
POST_DEPTS = {
    "vapes": {"vape-products"},
    "glass": {"glassware"},
    "rolling": {"rolling-essentials"},
    "accessories": {"smoking-accessories", "lighters-accessories"},
}
DEPT_TOPICS = {
    "vape-products": ["vapes"],
    "glassware": ["glass"],
    "rolling-essentials": ["rolling"],
    "smoking-accessories": ["accessories"],
    "lighters-accessories": ["accessories"],
    "other-merchandise": [],  # only keyword matches: no generic fallback
}

STOP = set("""
the and for with what how why when your you are can its it's that this from into than then them they their about
before after over under more most best buy buying choose choosing guide guides explained explain tips know need
lees summit lee missouri kansas city smoke shop shops lowkey store stores product products new real really work
works one two three four five does don't doesn't vs versus get make makes made which who will just like use using
used all any each every way ways rules rule what's here there per set kit pack count size sizes edition tips
""".split())

SYN = {
    "vaping": "vape", "vapes": "vape", "vaper": "vape", "disposables": "disposable", "e-liquid": "eliquid",
    "eliquids": "eliquid", "juice": "eliquid", "pods": "pod", "batteries": "battery", "510": "battery",
    "bong": "waterpipe", "bongs": "waterpipe", "water": "waterpipe", "beaker": "waterpipe", "pipes": "pipe",
    "papers": "paper", "cones": "cone", "wraps": "wrap", "blunt": "wrap", "cigarillo": "wrap", "cigarillos": "wrap",
    "lighters": "lighter", "torches": "torch", "butane": "torch", "grinders": "grinder", "cigars": "cigar",
    "ashtrays": "ashtray", "cleaner": "cleaning", "clean": "cleaning", "gummies": "edible", "edibles": "edible",
    "mushrooms": "mushroom", "amanita": "mushroom", "7-oh": "kratom", "7oh": "kratom", "thc": "cannabinoid",
    "thca": "cannabinoid", "delta": "cannabinoid", "delta-8": "cannabinoid", "thc-o": "cannabinoid", "cbd": "cannabinoid",
    "cbg": "cannabinoid", "hookahs": "hookah", "shisha": "hookah", "coals": "charcoal", "coal": "charcoal",
    "catchers": "catcher", "percs": "percolator", "perc": "percolator", "downstems": "downstem", "screens": "screen",
    "jars": "jar", "stash": "storage", "smell-proof": "storage", "cartridge": "battery", "cart": "battery",
    "carts": "battery", "vaporizers": "vaporizer", "mods": "mod", "cutters": "cutter", "humidity": "humidor",
    "humidors": "humidor", "detox": "detox", "trays": "tray", "filters": "tip", "crutch": "tip",
}


# only product concepts count: generic words ("leaf", "clear", "crystal", "safety") caused false matches
VOCAB = set("""
vape disposable eliquid pod battery coil vaporizer mod glass waterpipe pipe bowl downstem percolator catcher silicone
dab paper cone wrap tip tray rolling roller lighter torch flint wick grinder storage jar cleaning screen cigar humidor
cutter hookah charcoal kratom botanical mushroom edible cannabinoid detox nicotine pouch ashtray menthol tobacco
""".split())


def tokens(*texts):
    out = set()
    for t in texts:
        if not t:
            continue
        t = unicodedata.normalize("NFKD", str(t).lower()).encode("ascii", "ignore").decode()
        t = re.sub(r"battery wraps?", "battery", t)
        for w in re.findall(r"[a-z0-9][a-z0-9\-]*[a-z0-9]|[a-z0-9]", t):
            w = SYN.get(w, w)
            if len(w) < 3 or w in STOP or w.isdigit():
                continue
            if w.endswith("s") and len(w) > 4 and not w.endswith("ss"):
                w = SYN.get(w[:-1], w[:-1])
            if w in VOCAB:
                out.add(w)
    return out


def _post_tokens(post):
    kw = post.get("keywords") or ""
    return tokens(post.get("title"), post.get("seo_title"), kw.replace(",", " "))


def _prod_tokens(p):
    return tokens(p["name"], p["category"], p["dept_name"], (p.get("brand") or "").split(" (")[0])


def _tie(a, b):
    """Stable pseudo-random tie-breaker so posts with equal scores do not all show the same products."""
    return int(hashlib.md5(f"{a}|{b}".encode()).hexdigest()[:8], 16)


def _score(post, ptoks, prod, prtoks):
    shared = len(ptoks & prtoks)
    depts = POST_DEPTS.get(post["category"])
    if depts and prod["dept"] not in depts and shared < 2:
        return 0  # a topic guide (vapes, glass...) links to another department only on a strong match
    s = 2 * shared
    if depts and prod["dept"] in depts:
        s += 1.5
    return s


def related_products(post, prods, n=4, min_score=3):
    pt = _post_tokens(post)
    scored = [(_score(post, pt, p, _prod_tokens(p)), _tie(post.get("slug", post["title"]), p["slug"]), p) for p in prods]
    scored = [x for x in scored if x[0] >= min_score]
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    picks, brands = [], {}
    for s, _, p in scored:  # keep the block varied: at most 2 per brand
        b = (p.get("brand") or p["name"]).lower()
        if brands.get(b, 0) >= 2:
            continue
        brands[b] = brands.get(b, 0) + 1
        picks.append(p)
        if len(picks) == n:
            break
    return picks


def related_posts(prod, posts, n=3, min_score=2):
    prt = _prod_tokens(prod)
    scored = []
    for post in posts:
        s = _score(post, _post_tokens(post), prod, prt)
        if s >= min_score:
            scored.append((s, _tie(prod["slug"], post["slug"]), post))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    picks = [x[2] for x in scored[:n]]
    if len(picks) < 2:  # fall back to the newest guides on the department's topic
        topics = DEPT_TOPICS.get(prod["dept"], [])
        for post in sorted(posts, key=lambda x: x["date"], reverse=True):
            if post["category"] in topics and post not in picks:
                picks.append(post)
            if len(picks) >= 2:
                break
    return picks


def _front_matter(path):
    src = open(path, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---", src, re.S)
    meta = {}
    if not m:
        return meta
    for line in m.group(1).splitlines():
        if line.startswith("- ") or ":" not in line:
            continue
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    return meta


def load_posts(today=None):
    today = today or dt.date.today()
    posts = []
    for f in sorted(os.listdir(POSTS_DIR)):
        if not f.endswith(".md"):
            continue
        slug = f[:-3]
        meta = _front_matter(os.path.join(POSTS_DIR, f))
        if not meta.get("date") or not meta.get("title"):
            continue
        if dt.date.fromisoformat(meta["date"]) > today:
            continue
        if not os.path.exists(os.path.join(ROOT, "blog", slug + ".html")):
            continue
        meta["slug"] = slug
        posts.append(meta)
    return posts
