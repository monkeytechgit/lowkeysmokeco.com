"""Small SEO helpers shared by catalog-src/build.py and blog-src/build.py.

fit_title  - the most descriptive <title> that still fits Google's ~60-character display.
fit_desc   - a meta description of at most ~155 characters, cut at a sentence or word boundary.
"""
import re

TITLE_MAX = 60
DESC_MAX = 155


def fit_title(*candidates, limit=TITLE_MAX):
    """Return the first candidate that fits; if none fits, the shortest one (never cut mid-word)."""
    cands = [re.sub(r"\s+", " ", c).strip() for c in candidates if c]
    for c in cands:
        if len(c) <= limit:
            return c
    return min(cands, key=len)


def fit_desc(text, limit=DESC_MAX):
    s = re.sub(r"\s+", " ", text or "").strip()
    if len(s) <= limit:
        return s
    out = ""
    for sent in re.split(r"(?<=[.!?])\s+", s):
        if len(out) + len(sent) + 1 > limit:
            break
        out = (out + " " + sent).strip()
    if len(out) >= 90:
        return out
    cut = s[:limit - 1].rsplit(" ", 1)[0].rstrip(",;:—–- ")
    return cut + "…"
