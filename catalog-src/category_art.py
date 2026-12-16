"""Category artwork: product cut-outs on a dark, gold-lit background (assets/img/categories/{dept}.jpg/.webp)."""
import os
from PIL import Image, ImageDraw, ImageFilter, ImageChops

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "img", "products")
OUT = os.path.join(ROOT, "assets", "img", "categories")
W, H = 1200, 1500
PICKS = {  # dept -> (back-left, back-right, front) product slugs
    "vape-products": ("coastal-clouds-blueberry-limeade", "wulf-mods-uni-pro", "breeze-pro-disposable-vape"),
    "glassware": ("raw-glass-gravity-cone", "eyce-mini-beaker", "stundenglass-gravity-infuser"),
    "smoking-accessories": ("raw-crystal-ashtray", "wulf-mods-spatter-grinder", "randys-cleaning-kit"),
    "rolling-essentials": ("raw-classic-rolling-papers", "purple-dream-wraps", "backwoods-bourbon-dark-leaf-reserve"),
    "lighters-accessories": ("raw-phoenix-lighter", "ronsonol-lighter-fuel", "zippo-nfl-kansas-city-chiefs"),
    "other-merchandise": ("disco-twice-trip-gummies-mango-melon", "krave-kratom-capsules", "daily-pet-co-hip-joint-chews"),
}


def cutout(path, tol=24):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    # flood-fill near-white background from the borders into a mask
    mask = Image.new("L", (w + 2, h + 2), 0)
    pad = Image.new("RGB", (w + 2, h + 2), (255, 255, 255)); pad.paste(im, (1, 1))
    ImageDraw.floodfill(pad, (0, 0), (255, 0, 255), thresh=tol)
    r, g, b = pad.split()
    bgmask = ImageChops.multiply(ImageChops.multiply(r.point(lambda v: 255 if v == 255 else 0), g.point(lambda v: 255 if v == 0 else 0)), b.point(lambda v: 255 if v == 255 else 0))
    alpha = ImageChops.invert(bgmask).crop((1, 1, w + 1, h + 1)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    rgba = im.convert("RGBA"); rgba.putalpha(alpha)
    box = alpha.point(lambda v: 255 if v > 20 else 0).getbbox() or (0, 0, w, h)
    return rgba.crop(box)


def fit(im, maxw, maxh):
    s = min(maxw / im.width, maxh / im.height)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def background():
    bg = Image.new("RGB", (W, H), (0, 0, 0))
    glow = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(glow)
    d.ellipse((W * .08, H * .1, W * .92, H * .7), fill=120)
    glow = glow.filter(ImageFilter.GaussianBlur(170))
    gold = Image.new("RGB", (W, H), (212, 175, 55))
    bg = Image.composite(gold, bg, glow.point(lambda v: int(v * .55)))
    # floor line + scanlines
    d = ImageDraw.Draw(bg)
    for y in range(0, H, 4):
        d.line((0, y, W, y), fill=(0, 0, 0), width=1) if y % 8 == 0 else None
    d.line((W * .1, H * .7, W * .9, H * .7), fill=(212, 175, 55), width=2)
    return bg


def shadow(canvas, im, x, y):
    a = im.split()[3].point(lambda v: int(v * .6))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.putalpha(a)
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    canvas.alpha_composite(sh, (x + 14, y + 22))


def build(dept, slugs):
    canvas = background().convert("RGBA")
    l, r, f = [cutout(os.path.join(SRC, s + ".jpg")) for s in slugs]
    l, r = fit(l, 470, 640), fit(r, 470, 640)
    f = fit(f, 560, 700)
    floor = int(H * .7)
    for im, cx in ((l, W * .25), (r, W * .75)):
        x, y = int(cx - im.width / 2), floor - im.height - 30
        dim = Image.eval(im.convert("RGB"), lambda v: int(v * .72)).convert("RGBA"); dim.putalpha(im.split()[3])
        shadow(canvas, dim, x, y); canvas.alpha_composite(dim, (x, y))
    x, y = int(W / 2 - f.width / 2), floor - f.height + 10
    shadow(canvas, f, x, y); canvas.alpha_composite(f, (x, y))
    out = canvas.convert("RGB")
    out.save(os.path.join(OUT, dept + ".jpg"), "JPEG", quality=84, optimize=True, progressive=True)
    out.save(os.path.join(OUT, dept + ".webp"), "WEBP", quality=80, method=6)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for d, s in PICKS.items():
        build(d, s)
    print("ok", len(PICKS))
