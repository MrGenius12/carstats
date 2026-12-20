"""
CarStats.ie | Preview images for the "More on CarStats.ie" cards on the home page

Opens each section page in headless Chrome, takes a picture of one chart and saves it as
site-assets/img/sections/<key>.webp (480 x 270). Run after the section pages are built and
before build_home.py (the native dashboards workflow does this every month):
    python _tools/section_thumbs.py        (serves the repo on localhost:8765)
"""
import asyncio
import os
import subprocess
import sys
import time

from PIL import Image
from playwright.async_api import async_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "site-assets", "img", "sections")
W, H = 480, 270
BG = (22, 27, 34)

# key -> page and chart to picture
def latest_report():
    """URL of the newest monthly report (reports/YYYY-MM/), the page the home card links to."""
    d = os.path.join(BASE, "reports")
    ms = sorted(n for n in os.listdir(d) if len(n) == 7 and n[4] == "-" and os.path.isfile(os.path.join(d, n, "index.html")))
    return f"/reports/{ms[-1]}/" if ms else "/reports/"


# key -> page and element to picture; a third item "top" crops the top of a tall block (text, tables)
# instead of shrinking it whole, and a fourth sets the page width (narrower = larger text in the picture)
SHOTS = {
    "report": (latest_report(), ".rp-list", "top", 760),
    "models": ("/models/", "#ch-top"),
    "new-vs-used": ("/new-vs-used/", "#ch-share"),
    "licensing": ("/licensing/", "#ch-years"),
    "explore": ("/explore/registrations-over-time/", "#ex-chart"),
    "makes": ("/make/", "table.mk-all", "top", 760),
}


def fit(path, out, top=False):
    """Fill a 16:9 frame: crop the top of a wide chart, or scale a tall one (a map) into the frame."""
    im = Image.open(path).convert("RGB")
    w, h = im.size
    target = w * H / W
    if h > target * 1.4 and not top:
        im2 = im.resize((max(1, int(w * target / h)), int(target)), Image.LANCZOS)
        canvas = Image.new("RGB", (w, int(target)), BG)
        canvas.paste(im2, ((w - im2.size[0]) // 2, 0))
        im = canvas
    elif h > target:
        im = im.crop((0, 0, w, int(target)))
    else:
        canvas = Image.new("RGB", (w, int(target)), BG)
        canvas.paste(im, (0, int((target - h) / 2)))
        im = canvas
    im.resize((W, H), Image.LANCZOS).save(out, "WEBP", quality=80)


async def shoot():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1100, "height": 1000}, device_scale_factor=1)
        for key, shot in SHOTS.items():
            url, sel = shot[0], shot[1]
            top = len(shot) > 2 and shot[2] == "top"
            try:
                await pg.set_viewport_size({"width": shot[3] if len(shot) > 3 else 1100, "height": 1000})
                await pg.goto(f"http://localhost:8765{url}", wait_until="networkidle")
                await pg.wait_for_timeout(1800)
                await pg.evaluate("document.querySelectorAll('[class*=cookie]').forEach(e => e.remove())")
                el = await pg.query_selector(sel)
                if not el:
                    print("no chart", key, url, sel)
                    continue
                tmp = os.path.join(OUT, key + ".png")
                await el.screenshot(path=tmp)
                fit(tmp, os.path.join(OUT, key + ".webp"), top)
                os.remove(tmp)
                print("saved", key)
            except Exception as e:  # noqa: BLE001  a missing picture must not stop the monthly build
                print("failed", key, e)
        await b.close()


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765"], cwd=BASE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    try:
        asyncio.run(shoot())
    finally:
        srv.terminate()
