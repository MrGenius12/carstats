"""
CarStats.ie | Point every page at site-assets/js/analytics.js

Replaces the inline Google tag (or an older ?v= of the script) in all pages, the page
template and generate_insights.py. Run after changing analytics.js, so browsers fetch
the new version:
    python _tools/set_analytics.py
"""
import hashlib
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
V = hashlib.md5((ROOT / "site-assets/js/analytics.js").read_bytes()).hexdigest()[:8]
TAG = ('<!-- Google Analytics 4 with Consent Mode: see site-assets/js/analytics.js -->\n'
       f'<script src="/site-assets/js/analytics.js?v={V}"></script>')
OLD = re.compile(r"(?:<!-- Google tag[^\n]*-->\s*)?<script>\s*window\.dataLayer = (?:(?!</script>).)*</script>\s*"
                 r'<script async src="https://www\.googletagmanager\.com/gtag/js\?id=G-FDGVKJFFD3"></script>\s*'
                 r"<script>\s*gtag\('js', new Date\(\)\);\s*gtag\('config', 'G-FDGVKJFFD3'\);\s*</script>", re.S)
CUR = re.compile(r'<!-- Google Analytics 4 with Consent Mode[^\n]*-->\n<script src="/site-assets/js/analytics\.js\?v=\w+"></script>')


def main():
    n = 0
    files = [p for p in ROOT.rglob("*.html") if ".git" not in p.parts] + [ROOT / "generate_insights.py"]
    for p in files:
        s = p.read_text(encoding="utf-8")
        t = CUR.sub(TAG, OLD.sub(TAG, s))
        if t != s:
            p.write_text(t, encoding="utf-8", newline="\n")
            n += 1
    print("analytics tag:", n, "files, v" + V)


if __name__ == "__main__":
    main()
