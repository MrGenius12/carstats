"""
CarStats.ie | Preview images for the /explore/ cards

Opens each Explore dashboard (first view) in headless Chrome, takes a picture
of its chart and saves it as site-assets/img/explore/<slug>.webp (640 x 360).
Run after changing how a dashboard looks:
    python _tools/explore_thumbs.py        (serves the repo on localhost:8765)
"""
import asyncio
import os
import subprocess
import sys
import time

from PIL import Image
from playwright.async_api import async_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
from build_explore import DASHBOARDS  # noqa: E402

OUT = os.path.join(BASE, "site-assets", "img", "explore")
# the most telling view of each dashboard
PREVIEW = {"Engine type": "engine-type-by-year", "Transmission": "transmission-type-by-year", "Models": "top-10-models-by-year"}
W, H = 640, 360


async def shoot():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1240, "height": 1000}, device_scale_factor=1)
        for title, views in DASHBOARDS:
            slug = PREVIEW.get(title, views[0][0])
            await pg.goto(f"http://localhost:8765/explore/{slug}/", wait_until="networkidle")
            await pg.wait_for_timeout(1800)
            await pg.evaluate("document.querySelectorAll('[class*=cookie]').forEach(e => e.remove())")
            el = await pg.query_selector("#ex-chart")
            tmp = os.path.join(OUT, slug + ".png")
            await el.screenshot(path=tmp)
            im = Image.open(tmp).convert("RGB")
            # fill a 16:9 frame from the top of the chart
            w, h = im.size
            target = w * H / W
            if h > target * 1.6:            # tall map: scale the whole picture into the frame
                im2 = im.resize((int(w * target / h), int(target)), Image.LANCZOS)
                canvas = Image.new("RGB", (w, int(target)), (22, 27, 34))
                canvas.paste(im2, ((w - im2.size[0]) // 2, 0))
                im = canvas
            elif h > target:
                im = im.crop((0, 0, w, int(target)))
            else:
                canvas = Image.new("RGB", (w, int(target)), (22, 27, 34))
                canvas.paste(im, (0, int((target - h) / 2)))
                im = canvas
            im.resize((W, H), Image.LANCZOS).save(os.path.join(OUT, slug + ".webp"), "WEBP", quality=82)
            os.remove(tmp)
            print("saved", slug)
        return
        await b.close()


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765"], cwd=BASE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    try:
        asyncio.run(shoot())
    finally:
        srv.terminate()
