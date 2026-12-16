"""Load catalog-src/products.csv and turn the research columns into clean, customer-facing fields."""
import csv
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV = os.path.join(ROOT, "catalog-src", "products.csv")

# CSV category -> site department page (the six existing category pages)
DEPTS = {
    "vape-products": "Vape Products",
    "glassware": "Glassware",
    "smoking-accessories": "Smoking Accessories",
    "rolling-essentials": "Rolling Essentials",
    "lighters-accessories": "Lighters & Accessories",
    "other-merchandise": "Other Merchandise",
}
CAT_DEPT = {
    "Vapes & E-Liquids": "vape-products",
    "Vaporizers & Batteries": "vape-products",
    "Glass & Water Pipes": "glassware",
    "Silicone Pipes": "glassware",
    "Cleaning & Maintenance": "smoking-accessories",
    "Ashtrays & Storage": "smoking-accessories",
    "Hookah": "smoking-accessories",
    "Grinders & Rolling Accessories": "rolling-essentials",
    "Cigarillos & Wraps": "rolling-essentials",
    "Cigars": "rolling-essentials",
    "Lighters & Torches": "lighters-accessories",
    "CBD & Hemp": "other-merchandise",
    "Edibles & Mushroom Products": "other-merchandise",
    "Kratom & Botanicals": "other-merchandise",
    "Detox & Synthetic Urine": "other-merchandise",
    "Novelty & Seasonal": "other-merchandise",
    "Pet CBD": "other-merchandise",
}
# Categories that get a supplement-style disclaimer on the product page
WELLNESS = {"CBD & Hemp", "Edibles & Mushroom Products", "Kratom & Botanicals", "Pet CBD"}

# Short, shopper-friendly names where the CSV name is a research note or a duplicate
NAME = {
    1: "RAW Crystal Ashtray — Clear",
    2: "RAW Crystal Ashtray — Rainbow",
    35: "Disco Twice the Trip Gummies — Raspberry x Kiwi",
    36: "Disco Twice the Trip Gummies — Key Lime x Blue Razz",
    37: "Disco Twice the Trip Gummies — Mango x Melon",
    43: "Sense Glass Rainbow Beaker Water Pipe",
    46: "Futurola The Original Cones — Slim 98/26",
    50: "RAW Cone Tubes",
    53: "Coconut Hookah Charcoal",
    54: "Blend IndoBlend Botanical Tablets — Berry",
    55: "Blend IndoBlend Botanical Tablets — Blue Razz",
    56: "Blend IndoBlend Botanical Tablets — Green Apple",
    57: "Blend IndoBlend Botanical Tablets — Peach",
    58: "Blend IndoBlend Botanical Tablets — Strawberry",
    59: "Blend IndoBlend Botanical Tablets — Watermelon",
    63: "feel free CLASSIC Tonic",
    65: "mmelt Wonder Blend Tablets — Rocket Bomb Pop",
    66: "mmelt Wonder Blend Tablets — Sour Rainbow",
    72: "White Borneo Kratom",
    81: "Christmas Squishy Toys",
    82: "COCHIBA",
}
BRAND = {  # normalised brand for the brand filter
    15: "LooseLeaf", 16: "LooseLeaf", 17: "LooseLeaf", 18: "LooseLeaf",
    19: "ACID (Drew Estate)", 20: "Deadwood (Drew Estate)", 23: "Tabak Especial (Drew Estate)",
    31: "Quick Fix", 34: "Disco", 60: "Buzzin × Homiez", 61: "Buzzin × Homiez", 62: "Buzzin × Homiez",
    63: "feel free (Botanic Tonics)", 64: "Krave", 107: "Smyle Labs", 108: "Smyle Labs",
    110: "Wulf Mods", 111: "Wulf Mods", 112: "Yocan",
    53: "", 72: "", 81: "", 83: "",
}
VARIANT = {
    1: "Clear crystal glass", 2: "Rainbow iridescent glass", 3: "Calm · Lavender", 4: "Intimacy · Rose",
    5: "Passion · Floral", 6: "Soothing · Oat & Honey", 11: "Bourbon Dark Leaf · Reserve",
    12: "Detroit · Limited Edition", 13: "Philadelphia · Limited Edition", 14: "Limited Edition",
    15: "Cookies & Cream", 16: "Pound Cake", 17: "Cinnamon Milk", 18: "Purple Dream",
    20: "Toro · 6 x 50", 21: "Gigante · 6 x 60", 22: "Toro · 6 1/2 x 50", 23: "Robusto · 5 x 54",
    28: "Jumbo Pack", 31: "Plus kit", 33: "Cereal Crunch", 34: "Assorted flavors",
    35: "Raspberry x Kiwi", 36: "Key Lime x Blue Razz", 37: "Mango x Melon",
    39: "Character bowls + rocket stand", 40: "Collectible capsule tin", 42: "2026 “Prost and Roll”",
    43: "Rainbow striped", 45: "Sherlock style", 46: "Slim 98/26 · 800 count", 47: "Assorted colors",
    48: "Classic", 49: "Skate deck shape", 51: "Spatter finish · 4-piece", 63: "Classic",
    73: "Tyson Limited Edition", 74: "Kansas City Chiefs", 75: "Black / Natural", 77: "Assorted designs",
    78: "Black & white graphic", 79: "Purple", 80: "6-tube pole mounted", 81: "Assorted holiday figures",
    84: "Color-changing", 85: "Giant cone", 87: "With CBD + CBG", 88: "Assorted flavors", 89: "Cat treats",
    90: "Creamy Coconut", 91: "Pumpkin", 108: "Golden Edition", 109: "2.0", 110: "UNI Pro", 111: "UNI S",
    112: "2.0",
}


def slugify(s):
    s = s.lower().replace("&", " and ").replace("×", "x")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def cut(s):
    return re.split(r" \(| — ", s)[0].strip()


def unparen(s):
    """Drop a trailing parenthetical research note."""
    return re.sub(r"\s*\((?:[^()]|\([^()]*\))*\)\s*$", "", s).strip()


PHOTO_SUBS = [
    (r";\s*because[^.]*\.", "."),
    (r",? photographed on a glass shelf", ""),
    (r"\s*\((?:partially )?legible[^)]*\)", ""),
    (r"partially legible on box in (?:store|the photo|photo)", "printed on the box"),
    (r"\bPhoto shows two packagings\b", "Two packagings"),
    (r"\bPhoto (packaging|display header)\b", lambda m: m.group(1).capitalize()),
    (r"\b(printed|visible) on photo packaging\b", r"\1 on the packaging"),
    (r"\bper verified (product page|retailer listings?)\b", r"per \1"),
    (r"\bVerified listings\b", "Retailer listings"),
    (r"Photo only — not verified online\.\s*", ""),
    (r"\bas printed on the (box|bag|tub|pack|bottle|canister|sleeve) in the photo\b", r"as printed on the \1"),
    (r"\((?:also )?(?:printed|visible) on the (?:box|bag|bottle|pack)(?: in the photo)?\)", ""),
    (r"\(as (?:seen|printed) in (?:the )?photo\)", ""),
    (r"\bas seen in (?:the )?photo\b", "as seen in store"),
    (r"\bas printed in (?:the )?photo\b", "as printed on the pack"),
    (r"\(partially cropped[^)]*\)", ""),
    (r"\s*\(brand-level information only\)", ""),
    (r"\bprinted in (?:the )?photo\b", "printed on the pack"),
    (r"\bas shown in the photo\b", "as displayed in store"),
    (r"\bshown in the photo\b", "on our shelf"),
    (r"\bin the photo\b", "in store"),
    (r"\bin photo\b", "in store"),
    (r"\bThe photo shows\b", "Our shelf shows"),
    (r"\bthe photo\b", "our shelf"),
    (r"\bper verified listings?\b", "per retailer listings"),
    (r"\bverified listings\b", "retailer listings"),
    (r"\s{2,}", " "),
]
# Sentences / characteristics that only document the research process
DROP = re.compile(
    r"no specs claimed|none verified|not verified|no (?:exact )?matching|web searches|were not used|"
    r"not borrowed|was borrowed|were borrowed|no online data|no online product|no specifications are given|"
    r"no other (?:specifications|characteristics)|could not be (?:read|confirmed|established|determined)|"
    r"not legible|is not claimed|are not claimed|so no |placeholder|only (?:that|the) .*information|"
    r"is recorded here|recorded by its printed name|retail status not confirmed|"
    r"no single .* claimed|not counted as separate|grouped here|legib|identifiable|line-level|brand level|"
    r"recorded|not stated|claim is made|not specified|cannot be determined",
    re.I,
)


def clean(s):
    for a, b in PHOTO_SUBS:
        s = re.sub(a, b, s)
    return s.replace(" .", ".").replace(" ,", ",").replace("( ", "(").strip()


def sentences(s):
    return [x for x in re.split(r"(?<=[.!?])\s+(?=[A-Z“\"])", s) if x]


# prices are never published: drop any sentence, bullet or clause that quotes one
PRICE = re.compile(r"\$\s?\d|\bpre-?priced\b|\bprice[ds]?\b|\bpricing\b|\bMSRP\b|\bprice tag\b", re.I)


def clean_desc(s):
    keep = [clean(x) for x in sentences(s) if not DROP.search(x) and not PRICE.search(x)]
    return " ".join(k for k in keep if k)


def split_top(s, sep=";"):
    """Split on sep only outside parentheses."""
    parts, depth, cur = [], 0, ""
    for ch in s:
        depth += (ch == "(") - (ch == ")")
        if ch == sep and depth == 0:
            parts.append(cur); cur = ""
        else:
            cur += ch
    return [p.strip() for p in parts + [cur] if p.strip()]


def prune_parens(item):
    """Inside (...) drop '; '-separated clauses that only document legibility/research."""
    def fix(m):
        keep = [c for c in m.group(1).split("; ") if not DROP.search(c) and not PRICE.search(c)]
        return f"({'; '.join(keep)})" if keep else ""
    return re.sub(r"\(([^()]*)\)", fix, item).strip()


def clean_chars(s):
    out = []
    for item in split_top(s):
        item = prune_parens(item)
        if PRICE.search(item):
            continue
        head, _, tail = item.partition(" — ")
        if tail and re.search(r"legib|claim|photo|verif|confirm", tail, re.I):
            item = head
        if DROP.search(item) and not re.search(r"\d", head):
            continue
        item = re.sub(r",? (?:the )?(?:count|size|strength|exact)[^,]*not legible[^,]*$", "", item, flags=re.I)
        item = clean(item)
        if DROP.search(item):
            item = re.split(r"[,—;]\s*(?=[^,—;]*(?:legib|claim))", item)[0].strip()
        if item and not DROP.search(item):
            out.append(item[0].upper() + item[1:])
    return out


def short_size(s):
    s = "; ".join(x for x in re.split(r";\s*| — ", s) if not re.search(r"legib|photo|stated", x, re.I) or re.search(r"\(", x))
    s = unparen(s).strip()
    if not s or re.match(r"(not|none)\b", s, re.I):
        return ""
    s = re.sub(r"\s*\([^)]*\)", "", s)
    s = re.sub(r"\bas printed(?: in (?:the )?photo)?\b", "", s)
    return s.strip(" ;,")


def domain(url):
    m = re.match(r"https?://(?:www\.)?([^/]+)", url or "")
    return m.group(1).lower() if m else ""


def load():
    rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
    prods = []
    for r in rows:
        n = int(r["#"])
        name = NAME.get(n) or unparen(r["Product Name"]).replace(" — ", " — ")
        brand = BRAND.get(n, cut(r["Brand"]))
        if re.match(r"not legible", brand, re.I):
            brand = ""
        var = VARIANT.get(n)
        if var is None:
            v = cut(r["Variant"])
            var = "" if (re.match(r"(not|none|general|multiple)\b", v, re.I) or v.lower() in name.lower()) else v
        img = os.path.basename(r["Local Image File"])
        slug = re.sub(r"^\d+-", "", os.path.splitext(img)[0])
        cat = r["Category"].strip()
        prods.append({
            "n": n, "sku": f"LK-{n:03d}", "slug": slug, "name": name, "brand": brand,
            "brand_slug": slugify(brand) if brand else "unbranded",
            "variant": var, "category": cat, "cat_slug": slugify(cat),
            "dept": CAT_DEPT[cat], "dept_name": DEPTS[CAT_DEPT[cat]],
            "desc": clean_desc(r["Description"]), "chars": clean_chars(r["Characteristics"]),
            "size": short_size(r["Size/Count"]), "price": "",
            "verified": r["Verified"].strip().lower() == "yes",
            "image_type": r["Image Type"].strip(), "image_src": img,
            "image_url": r["Image URL"].strip(), "source_url": r["Source Page URL"].strip(),
            "wellness": cat in WELLNESS,
        })
    slugs = [p["slug"] for p in prods]
    assert len(set(slugs)) == len(slugs), "duplicate slugs"
    return prods
