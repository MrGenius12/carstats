"""Write the 'Next update' line into the footer of every page.

The CSO publishes each month's figures around the middle of the following
month, so the next update is due mid-month, two months after the latest CSO
month in site-assets/data/models.json. Run after the builders, before commit.
"""
import json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def next_update_text():
    latest = json.loads((ROOT / "site-assets/data/models.json").read_text())["months"][-1]
    y, m = int(latest[:4]), int(latest[5:7])
    m += 2
    if m > 12:
        y, m = y + 1, m - 12
    return f"Updated monthly, usually mid-month. Next update: mid-{MONTHS[m - 1]} {y}"


def main():
    line = ('<div class="footer-next" style="grid-column:1/-1;text-align:center;font-size:13px;color:#6e7681;margin-top:10px">'
            + next_update_text() + '</div>\n')
    old = re.compile(r'[ \t]*<div class="footer-next"[^>]*>.*?</div>\n?')
    files = [p for p in ROOT.rglob("*.html") if ".git" not in p.parts] + [ROOT / "_tools/page_template.html"]
    n = 0
    for p in files:
        s = p.read_text(encoding="utf-8")
        if '<footer id="about">' not in s:
            continue
        t = old.sub("", s)
        t = t.replace("</footer>", "  " + line + "</footer>", 1)
        if t != s:
            p.write_text(t, encoding="utf-8")
            n += 1
    print(f"next_update: {n} pages -> {next_update_text()}")


if __name__ == "__main__":
    main()
