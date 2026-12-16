"""Optimise product photos: assets/img/product-images/* -> assets/img/products/{slug}[-sm].{jpg,webp}."""
import json
import os
from PIL import Image

from data import ROOT, load

SRC = os.path.join(ROOT, "assets", "img", "product-images")
OUT = os.path.join(ROOT, "assets", "img", "products")
SIZES = {"": 1000, "-sm": 480}


def run(prods, force=False):
    os.makedirs(OUT, exist_ok=True)
    dims = {}
    for p in prods:
        src = os.path.join(SRC, p["image_src"])
        stamp = os.path.getmtime(src)
        im = None
        for suf, maxw in SIZES.items():
            jpg = os.path.join(OUT, f"{p['slug']}{suf}.jpg")
            webp = os.path.join(OUT, f"{p['slug']}{suf}.webp")
            if not force and os.path.exists(jpg) and os.path.exists(webp) and os.path.getmtime(jpg) >= stamp:
                with Image.open(jpg) as done:
                    dims[p["slug"] + suf] = done.size
                continue
            if im is None:
                im = Image.open(src)
                im.load()
                if im.mode in ("RGBA", "LA", "P"):
                    im = im.convert("RGBA")
                    bg = Image.new("RGB", im.size, (255, 255, 255))
                    bg.paste(im, mask=im.split()[3])
                    im = bg
                else:
                    im = im.convert("RGB")
            r = im.copy()
            r.thumbnail((maxw, maxw), Image.LANCZOS)
            r.save(jpg, "JPEG", quality=82, optimize=True, progressive=True)
            r.save(webp, "WEBP", quality=80, method=6)
            dims[p["slug"] + suf] = r.size
    return dims


if __name__ == "__main__":
    d = run(load(), force=True)
    json.dump(d, open(os.path.join(ROOT, "catalog-src", "dims.json"), "w"))
    print(len(d), "renditions")
