"""
CarStats.ie | Placeholder make logos

Every make in our data that has no brand logo (see import_logos.py) gets a plain
white chip with its name in grey, the same size as the real logo chips, so lists
and charts keep an even column. Real logos are never overwritten.

Runs in the workflow after export_site_data, before the page builders:
    python _tools/placeholder_logos.py
Writes site-assets/img/makes/<slug>.webp and adds the make to site-assets/data/make_logos.json.
"""
import glob
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
from build_makes import slugify  # noqa: E402

DATA = os.path.join(BASE, "site-assets", "data")
OUT = os.path.join(BASE, "site-assets", "img", "makes")
MAP = os.path.join(DATA, "make_logos.json")
CW, CH, PAD = 96, 64, 9                 # same white chip as import_logos.py (2x of 48 x 32)
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]


def font(size):
    for f in FONTS:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def names_in_data():
    """Upper-case make names from the make pages and the new / used / commercial dashboards."""
    out = set()
    for f in glob.glob(os.path.join(DATA, "makes", "*.json")):
        out.add(json.load(open(f, encoding="utf-8"))["name"].upper())

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("Make", "makes", "top_makes") and isinstance(v, list):
                    for r in v:
                        if isinstance(r, list) and r and isinstance(r[0], str):
                            out.add(r[0].upper())
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for f in ("new_cars.json", "used_cars.json", "commercial.json"):
        p = os.path.join(DATA, f)
        if os.path.exists(p):
            walk(json.load(open(p, encoding="utf-8")))
    junk = ("OTHER", "OTHERS", "ALL OTHER MAKES", "UNKNOWN", "UNIDENTIFIED", "MISC.MAKES", "PRIVATE IMPORT", "NC")
    return {n for n in out if n and n not in junk}


def chip(name, path):
    text = name.upper()
    words = text.split()
    if len(text) > 9 and len(words) > 1:
        text = "".join(w[0] for w in words)          # initials for long two-word names
    im = Image.new("RGB", (CW, CH), "white")
    d = ImageDraw.Draw(im)
    size = 30
    while size > 12:
        f = font(size)
        l, t, r, b = d.textbbox((0, 0), text, font=f)
        if r - l <= CW - 2 * PAD:
            break
        size -= 1
    d.text(((CW - (r - l)) / 2 - l, (CH - (b - t)) / 2 - t), text, font=f, fill="#4a4f57")
    im.save(path, "WEBP", quality=90)


def main():
    m = json.load(open(MAP, encoding="utf-8"))
    made = []
    for name in sorted(names_in_data()):
        slug = m.get(name) or slugify(name)
        p = os.path.join(OUT, slug + ".webp")
        if not os.path.exists(p):
            chip(name, p)
            made.append(name)
        m.setdefault(name, slug)
    json.dump(dict(sorted(m.items())), open(MAP, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("placeholder logos:", ", ".join(made) or "none needed")


if __name__ == "__main__":
    main()
