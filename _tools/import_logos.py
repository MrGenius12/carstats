"""
CarStats.ie | Make logos

Copies brand logos for every make in our data (cars, vans, trucks, buses) from the open car-logos-dataset
(github.com/filippofilip95/car-logos-dataset, MIT; the logos stay trademarks of
their owners and are used only to identify each make).

    git clone --depth 1 https://github.com/filippofilip95/car-logos-dataset /tmp/logos/ds
    python _tools/import_logos.py /tmp/logos/ds

Writes site-assets/img/makes/<slug>.webp (logo on a white 96 x 64 chip) and
site-assets/data/make_logos.json  {"TOYOTA": "toyota", ...}.
"""
import json
import os
import re
import sys

import pyarrow.parquet as pq
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
from build_makes import slugify  # noqa: E402

DS = sys.argv[1] if len(sys.argv) > 1 else "/tmp/logos/ds"
OUT = os.path.join(BASE, "site-assets", "img", "makes")
ALIAS = {}                              # our make name -> dataset slug, when the names differ
CW, CH, PAD = 96, 64, 9                 # white chip, 2x of the 48 x 32 display size


def key(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def main():
    data = json.load(open(os.path.join(DS, "logos", "data.json")))
    by_key = {key(d["name"]): d["slug"] for d in data}
    by_slug = {d["slug"] for d in data}
    makes = set()
    for f in ("new", "used"):
        makes |= set(pq.read_table(os.path.join(BASE, "site-assets/data/explore", f + ".parquet"), columns=["make"]).column("make").to_pylist())
    # vans, trucks and buses (commercial.json from build_commercial.py)
    cj = os.path.join(BASE, "site-assets/data/commercial.json")
    if os.path.exists(cj):
        for seg in json.load(open(cj))["segments"]:
            for y in seg["years"].values():
                makes |= {r[0] for r in y.get("Make", [])}
    # all vehicle types from the CSO licensing data (licensing.json from build_licensing.py)
    lj = os.path.join(BASE, "site-assets/data/licensing.json")
    if os.path.exists(lj):
        for c in json.load(open(lj))["classes"]:
            for per in c["makes"].values():
                for rows in per.values():
                    makes |= {r[0] for r in rows if r[0] != "All other makes"}
    os.makedirs(OUT, exist_ok=True)
    out, missing = {}, []
    for m in sorted(makes):
        ds = ALIAS.get(m) or by_key.get(key(m)) or (key(m) if key(m) in by_slug else None)
        src = ds and os.path.join(DS, "logos", "optimized", ds + ".png")
        if not src or not os.path.exists(src):
            missing.append(m)
            continue
        im = Image.open(src).convert("RGBA")
        im = im.crop(im.getbbox())
        w, h = im.size
        s = min((CH - 2 * PAD) / h, (CW - 2 * PAD) / w)
        im = im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)
        # logos sit on a white rounded chip so dark marks stay visible on the dark site
        chip = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        ImageDraw.Draw(chip).rounded_rectangle((0, 0, CW - 1, CH - 1), 12, fill=(255, 255, 255, 255))
        chip.alpha_composite(im, ((CW - im.size[0]) // 2, (CH - im.size[1]) // 2))
        im = chip
        sl = slugify(m)
        im.save(os.path.join(OUT, sl + ".webp"), "WEBP", quality=90, method=6)
        out[m] = sl
    json.dump(out, open(os.path.join(BASE, "site-assets/data/make_logos.json"), "w"), indent=0, sort_keys=True)
    print(len(out), "logos,", "no logo for:", ", ".join(missing))


if __name__ == "__main__":
    main()
