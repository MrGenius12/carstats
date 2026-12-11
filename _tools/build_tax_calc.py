"""
CarStats.ie | Motor tax calculator (/motor-tax-calculator/)

Annual, half-year and quarterly motor tax for a private car in Ireland, under the three
systems that run side by side: CO2 bands for cars first registered from 2021 (WLTP),
CO2 bands for 1 July 2008 to 2020 (NEDC), engine size for cars before July 2008.

RATES: Department of Transport, "Rates of duty on motor vehicles", effective 1 January 2021.
Unchanged by Budgets 2022 to 2027 (Budget 2027 changed VRT only). CHECKED below says when
the table was last compared with the official one: re-check after every October budget.
    python _tools/build_tax_calc.py
"""

import json
import os
import re
import sys
from html import escape

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
from build_commercial import PAGE_CSS, TEMPLATE  # noqa: E402
import static_figures as sf  # noqa: E402

CHECKED = "11 December 2026"
PATH = "/motor-tax-calculator/"

# (band, CO2 from, CO2 to inclusive, annual, half-year, quarterly)
WLTP = [("A", 0, 0, 120, 66, 33), ("A1", 1, 50, 140, 77, 39), ("A2", 51, 80, 150, 83, 42), ("A3", 81, 90, 160, 88, 45),
        ("A4", 91, 100, 170, 94, 48), ("A5", 101, 110, 180, 99, 50), ("A6", 111, 120, 190, 105, 53), ("B1", 121, 130, 200, 111, 56),
        ("B2", 131, 140, 210, 116, 59), ("C1", 141, 150, 270, 149, 76), ("C2", 151, 160, 280, 155, 79), ("D", 161, 170, 420, 233, 118),
        ("E", 171, 190, 600, 333, 169), ("F1", 191, 200, 790, 438, 223), ("F2", 201, 225, 1250, 693, 353), ("G", 226, None, 2400, 1332, 678)]
NEDC = [("A0", 0, 0, 120, 66, 33), ("A1", 1, 80, 170, 94, 48), ("A2", 81, 100, 180, 99, 50), ("A3", 101, 110, 190, 105, 53),
        ("A4", 111, 120, 200, 111, 56), ("B1", 121, 130, 270, 149, 76), ("B2", 131, 140, 280, 155, 79), ("C", 141, 155, 400, 222, 113),
        ("D", 156, 170, 600, 333, 169), ("E", 171, 190, 790, 438, 223), ("F", 191, 225, 1250, 693, 353), ("G", 226, None, 2400, 1332, 678)]
# (cc from, cc to inclusive, annual, half-year, quarterly)
CC = [(0, 1000, 199, 110, 56), (1001, 1100, 299, 165, 84), (1101, 1200, 330, 183, 93), (1201, 1300, 358, 198, 101),
      (1301, 1400, 385, 213, 108), (1401, 1500, 413, 229, 116), (1501, 1600, 514, 285, 145), (1601, 1700, 544, 301, 153),
      (1701, 1800, 636, 352, 179), (1801, 1900, 673, 373, 190), (1901, 2000, 710, 394, 200), (2001, 2100, 906, 502, 255),
      (2101, 2200, 951, 527, 268), (2201, 2300, 994, 551, 280), (2301, 2400, 1034, 573, 292), (2401, 2500, 1080, 599, 305),
      (2501, 2600, 1294, 718, 365), (2601, 2700, 1345, 746, 379), (2701, 2800, 1391, 772, 392), (2801, 2900, 1443, 800, 407),
      (2901, 3000, 1494, 829, 422), (3001, None, 1809, 1003, 511)]
ELECTRIC = (120, 66, 33)

FAQ = [
    ("How much is motor tax on an electric car in Ireland?",
     "A fully electric car pays €120 a year, the lowest rate, whenever it was registered. Half-year is €66 and quarterly €33."),
    ("Is it cheaper to pay motor tax for a full year?",
     "Yes. A half-year payment is 55.5% of the annual rate and a quarterly payment is 28.25%, so paying twice a year costs about "
     "11% more over a year and paying four times about 13% more."),
    ("How is motor tax worked out for a car registered before July 2008?",
     "Cars first registered before 1 July 2008 are taxed on engine size, from €199 a year for up to 1,000cc to €1,809 for more than 3,000cc."),
    ("Which table applies to a car registered from 2021?",
     "Cars first registered from 1 January 2021 use the WLTP table, which has more bands. Cars registered from 1 July 2008 to the end of "
     "2020 use the older NEDC table. The CO2 figure and band are on the Vehicle Registration Certificate."),
    ("Did Budget 2027 change motor tax?",
     "No. Motor tax rates for private cars stay the same in 2027. Budget 2027 raised VRT, the tax paid when a car is first registered, "
     "by one percentage point for cars above 80g/km from 1 January 2027."),
    ("Where do I pay motor tax?",
     'Online at motortax.ie with the PIN from your renewal reminder, or at your local motor tax office.'),
]


def band_table(rows, unit):
    out = []
    for i, r in enumerate(rows):
        if unit == "g":
            b, lo, hi, a, h, q = r
            rng = "0" if hi == 0 else (f"{lo}–{hi}" if hi else f"over {lo - 1}")
            out.append(f'<tr data-i="{i}"><td>{b}</td><td>{rng}</td><td>€{sf.fmt(a)}</td><td>€{h}</td><td>€{q}</td></tr>')
        else:
            lo, hi, a, h, q = r
            rng = f"up to {sf.fmt(hi)}" if lo == 0 else (f"{sf.fmt(lo)}–{sf.fmt(hi)}" if hi else f"over {sf.fmt(lo - 1)}")
            out.append(f'<tr data-i="{i}"><td>{rng}</td><td>€{sf.fmt(a)}</td><td>€{h}</td><td>€{q}</td></tr>')
    return "".join(out)


CSS = """
  .tx-wrap { max-width: 980px; }
  .tx-form { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-top: 6px; }
  .tx-form label { display: block; font-size: 13px; color: #8b949e; margin-bottom: 6px; }
  .tx-form select, .tx-form input { width: 100%; box-sizing: border-box; background: #0f1419; color: #e8eaed; border: 1px solid #2a2f38; border-radius: 8px; padding: 10px 12px; font: inherit; font-size: 15px; }
  .tx-form input:focus, .tx-form select:focus { outline: none; border-color: #2F6FED; }
  .tx-check { display: flex; align-items: center; gap: 8px; font-size: 14px; color: #c9d1d9; margin-top: 4px; }
  .tx-check input { width: auto; }
  .tx-hint { font-size: 12px; color: #8b949e; margin-top: 6px; line-height: 1.45; }
  .tx-out { display: grid; grid-template-columns: 1.3fr 1fr 1fr; gap: 12px; margin-top: 18px; }
  .tx-k { background: #0f1419; border: 1px solid #2a2f38; border-radius: 10px; padding: 14px 16px; }
  .tx-k .l { font-size: 12px; color: #8b949e; text-transform: uppercase; letter-spacing: .04em; }
  .tx-k .v { font-size: 30px; font-weight: 700; color: #e8eaed; margin-top: 4px; }
  .tx-k.main .v { font-size: 38px; color: #4f8cff; }
  .tx-k .s { font-size: 13px; color: #8b949e; margin-top: 4px; }
  .tx-note { margin-top: 12px; font-size: 14px; color: #c9d1d9; line-height: 1.55; }
  .tx-table tr.on td { background: rgba(47,111,237,.18); color: #e8eaed; font-weight: 600; }
  .tx-text h2 { font-size: 18px; margin: 0 0 8px; }
  .tx-text p, .tx-text li { font-size: 15px; line-height: 1.65; color: #c9d1d9; }
  .tx-text a, .tx-note a { color: #4f8cff; }
  .tx-src { font-size: 13px; color: #8b949e; line-height: 1.5; }
  @media (max-width: 640px) { .tx-out { grid-template-columns: 1fr 1fr; } .tx-k.main { grid-column: 1 / -1; } .tx-k .v { font-size: 24px; } }
"""

JS = r"""
<script>
(function () {
  var T = __DATA__;
  var $ = function (id) { return document.getElementById(id); };
  var fmt = function (n) { return '€' + n.toLocaleString('en-IE'); };
  function pickCo2(rows, g) { for (var i = 0; i < rows.length; i++) { var r = rows[i]; if (g >= r[1] && (r[2] === null || g <= r[2])) return i; } return rows.length - 1; }
  function pickCc(cc) { for (var i = 0; i < T.cc.length; i++) { var r = T.cc[i]; if (cc >= r[0] && (r[1] === null || cc <= r[1])) return i; } return T.cc.length - 1; }
  function showTable(which, i) {
    ['wltp', 'nedc', 'cc'].forEach(function (k) { $('tb-' + k).hidden = k !== which; });
    document.querySelectorAll('.tx-table tr.on').forEach(function (r) { r.classList.remove('on'); });
    if (which && i !== null) { var tr = document.querySelector('#tb-' + which + ' tr[data-i="' + i + '"]'); if (tr) tr.classList.add('on'); }
  }
  function render(a, h, q, label, note) {
    $('o-a').textContent = fmt(a); $('o-band').textContent = label;
    $('o-h').textContent = fmt(h); $('o-hs').textContent = fmt(h * 2) + ' a year, ' + fmt(h * 2 - a) + ' more';
    $('o-q').textContent = fmt(q); $('o-qs').textContent = fmt(q * 4) + ' a year, ' + fmt(q * 4 - a) + ' more';
    $('o-note').innerHTML = note || '';
  }
  function nextBand(rows, i, g, unit) {
    if (i + 1 >= rows.length) return '';
    var n = rows[i + 1], lim = rows[i][unit === 'g' ? 2 : 1];
    var gap = lim - g + 1;
    return 'Only ' + gap + (unit === 'g' ? ' g/km' : 'cc') + ' more and it would be ' + (unit === 'g' ? 'band ' + n[0] + ', ' : '') + fmt(unit === 'g' ? n[3] : n[2]) + ' a year.';
  }
  function calc() {
    var sys = $('f-sys').value, ev = $('f-ev').checked;
    var g = parseInt($('f-co2').value, 10), cc = parseInt($('f-cc').value, 10);
    $('w-co2').hidden = ev || sys === 'cc'; $('w-cc').hidden = ev || (sys !== 'cc' && sys !== 'h1');
    var url = new URL(location.href); url.searchParams.set('reg', sys);
    ['co2', 'cc'].forEach(function (k) { var v = $('f-' + k).value, used = !ev && !$('w-' + k).hidden; if (v && used) url.searchParams.set(k, v); else url.searchParams.delete(k); });
    if (ev) url.searchParams.set('ev', '1'); else url.searchParams.delete('ev');
    history.replaceState(null, '', url);
    if (ev) { render(T.ev[0], T.ev[1], T.ev[2], 'Electric car, flat rate', 'Fully electric cars pay the lowest rate whatever their age.'); showTable(sys === 'cc' ? 'cc' : sys === 'wltp' ? 'wltp' : 'nedc', 0); return; }
    if (sys === 'cc' || sys === 'h1') {
      var ok = isFinite(cc) && cc > 0, okg = isFinite(g) && g >= 0;
      if (sys === 'h1') {
        if (!ok && !okg) { render(0, 0, 0, 'Enter engine size and CO2', ''); showTable('nedc', null); return; }
        var ic = ok ? pickCc(cc) : null, ig = okg ? pickCo2(T.nedc, g) : null;
        var ac = ic !== null ? T.cc[ic][2] : Infinity, ag = ig !== null ? T.nedc[ig][3] : Infinity;
        if (ag <= ac) { var r = T.nedc[ig]; render(r[3], r[4], r[5], 'CO2 band ' + r[0] + ' (lower of the two)', ok ? 'By engine size it would be ' + fmt(ac) + '.' : ''); showTable('nedc', ig); }
        else { var r2 = T.cc[ic]; render(r2[2], r2[3], r2[4], 'Engine size (lower of the two)', okg ? 'By CO2 it would be ' + fmt(ag) + '.' : ''); showTable('cc', ic); }
        return;
      }
      if (!ok) { render(0, 0, 0, 'Enter the engine size', ''); showTable('cc', null); return; }
      var i = pickCc(cc), rr = T.cc[i];
      render(rr[2], rr[3], rr[4], sf(cc) + 'cc engine', ''); showTable('cc', i); return;
    }
    var rows = T[sys];
    if (!(isFinite(g) && g >= 0)) { render(0, 0, 0, 'Enter the CO2 figure', ''); showTable(sys, null); return; }
    var j = pickCo2(rows, g), b = rows[j];
    render(b[3], b[4], b[5], 'Band ' + b[0] + ', ' + g + ' g/km', nextBand(rows, j, g, 'g')); showTable(sys, j);
  }
  function sf(n) { return n.toLocaleString('en-IE'); }
  var q = new URLSearchParams(location.search);
  if (q.get('reg') && $('f-sys').querySelector('option[value="' + q.get('reg') + '"]')) $('f-sys').value = q.get('reg');
  if (q.get('co2')) $('f-co2').value = q.get('co2');
  if (q.get('cc')) $('f-cc').value = q.get('cc');
  if (q.get('ev')) $('f-ev').checked = true;
  ['f-sys', 'f-ev', 'f-co2', 'f-cc'].forEach(function (id) { $(id).addEventListener('input', calc); $(id).addEventListener('change', calc); });
  calc();
})();
</script>
"""


def build():
    body = f"""
<div class="cv-wrap tx-wrap">
  <div class="cv-card wide" id="calc">
    <h2>Work out your motor tax</h2>
    <div class="tx-form">
      <div><label for="f-sys">When was the car first registered?</label>
        <select id="f-sys">
          <option value="wltp">From 1 January 2021</option>
          <option value="nedc" selected>1 July 2008 to 31 December 2020</option>
          <option value="h1">1 January to 30 June 2008</option>
          <option value="cc">Before 2008</option>
        </select>
        <div class="tx-hint">Use the date of first registration in Ireland. For an imported car, see the note below.</div></div>
      <div id="w-co2"><label for="f-co2">CO2 emissions, g/km</label>
        <input id="f-co2" type="number" inputmode="numeric" min="0" max="999" placeholder="e.g. 128" value="128">
        <div class="tx-hint">On the Vehicle Registration Certificate (logbook).</div></div>
      <div id="w-cc" hidden><label for="f-cc">Engine size, cc</label>
        <input id="f-cc" type="number" inputmode="numeric" min="1" max="9999" placeholder="e.g. 1598">
        <div class="tx-hint">On the logbook. 1.6 litre is about 1,600cc.</div></div>
      <div><label>&nbsp;</label><label class="tx-check"><input id="f-ev" type="checkbox"> Fully electric car</label></div>
    </div>
    <div class="tx-out">
      <div class="tx-k main"><div class="l">Per year</div><div class="v" id="o-a">–</div><div class="s" id="o-band"></div></div>
      <div class="tx-k"><div class="l">Half-year</div><div class="v" id="o-h">–</div><div class="s" id="o-hs"></div></div>
      <div class="tx-k"><div class="l">Quarterly</div><div class="v" id="o-q">–</div><div class="s" id="o-qs"></div></div>
    </div>
    <p class="tx-note" id="o-note"></p>
    <p class="tx-note">Pay at <a href="https://www.motortax.ie/" rel="noopener" target="_blank">motortax.ie</a>.
      To check whether a car is taxed and has an NCT, see <a href="/guides/check-motor-tax-and-nct/">how to check motor tax and NCT</a>.</p>
  </div>

  <div class="cv-card wide tx-table">
    <h2>Motor tax rates for private cars</h2>
    <p class="sub">The row for your car is highlighted</p>
    <table class="cv-table" id="tb-wltp" hidden><tr><th>Band</th><th>CO2 g/km</th><th>Annual</th><th>Half-year</th><th>Quarterly</th></tr>{band_table(WLTP, "g")}</table>
    <table class="cv-table" id="tb-nedc"><tr><th>Band</th><th>CO2 g/km</th><th>Annual</th><th>Half-year</th><th>Quarterly</th></tr>{band_table(NEDC, "g")}</table>
    <table class="cv-table" id="tb-cc" hidden><tr><th>Engine cc</th><th>Annual</th><th>Half-year</th><th>Quarterly</th></tr>{band_table(CC, "c")}</table>
  </div>

  <div class="cv-card wide tx-text">
    <h2>How motor tax works in Ireland</h2>
    <p>Three rate tables run side by side, and the date a car was first registered decides which one applies:</p>
    <ul>
      <li><b>From 1 January 2021:</b> 16 bands based on the WLTP CO2 figure, from €120 to €2,400 a year.</li>
      <li><b>1 July 2008 to 31 December 2020:</b> 12 bands based on the older NEDC CO2 figure, from €120 to €2,400.</li>
      <li><b>Before July 2008:</b> engine size, from €199 for up to 1,000cc to €1,809 above 3,000cc. New cars registered from 1 January to 30 June 2008 pay whichever is lower, the engine size rate or the CO2 rate.</li>
    </ul>
    <p>Fully electric cars pay €120 a year under every table. Paying for a full year is cheapest: two half-year payments cost about 11% more, four quarterly payments about 13% more.</p>
    <h2>Imported used cars</h2>
    <p>For a car imported from the UK or elsewhere, the table depends on the car's CO2 test and its registration dates. The CO2 figure used in Ireland is shown on the Vehicle Registration Certificate issued after the car's VRT registration. If you are about to buy an import, ask the seller for the logbook or check with your local motor tax office. <a href="/used-imports/">See how many used cars are imported</a>.</p>
    <h2>Did Budget 2027 change motor tax?</h2>
    <p>No. Private car motor tax rates have stayed the same since January 2021. Budget 2027 changed VRT, the one-off tax paid when a car is first registered: from 1 January 2027 it rises by one percentage point for cars above 80g/km.</p>
    <p>Before buying, it is also worth checking the car's history: <a href="/car-check-comparison/">car check services compared</a> and <a href="/where-to-buy-a-car/">where to buy a car in Ireland</a>.</p>
  </div>

  <div class="cv-card wide hm-faq tx-text" id="faq">
    <h2>Questions</h2>
    {''.join(f"<details><summary>{escape(q)}</summary><p>{a}</p></details>" for q, a in FAQ)}
  </div>
  <p class="tx-src">Rates: Department of Transport, rates of duty on motor vehicles (effective 1 January 2021), private cars. Checked against the official tables on {CHECKED}. This calculator is a guide: the amount on your renewal notice is the one that applies.</p>
</div>
"""
    data = {"wltp": WLTP, "nedc": NEDC, "cc": CC, "ev": ELECTRIC}
    js = JS.replace("__DATA__", json.dumps(data))

    s = open(TEMPLATE, encoding="utf-8").read()
    title = "Motor Tax Calculator Ireland 2027: Rates by CO2 and Engine Size | CarStats.ie"
    h1 = "Motor tax calculator"
    desc = ("Work out the motor tax on your car in Ireland: annual, half-year and quarterly, for cars taxed on CO2 (2008 onwards, WLTP from 2021) "
            "or engine size (before 2008). Rates unchanged for 2027.")
    url = "https://carstats.ie" + PATH
    s = re.sub(r"<title>.*?</title>", f"<title>{escape(title)}</title>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(desc) + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(title) + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": "Buying Tools", "item": "https://carstats.ie/buying-tools/"},
        {"@type": "ListItem", "position": 3, "name": "Motor Tax Calculator", "item": url}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    extra = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}} for q, a in FAQ]},
        {"@context": "https://schema.org", "@type": "WebApplication", "name": "Motor tax calculator Ireland", "url": url,
         "applicationCategory": "FinanceApplication", "operatingSystem": "Any", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
         "publisher": {"@type": "Organization", "name": "CarStats.ie"}}]
    s = s.replace("</head>", "".join('<script type="application/ld+json">' + json.dumps(x) + "</script>\n" for x in extra) + "</head>", 1)
    faq_css = re.search(r"  \.hm-faq details \{.*?\.hm-faq a \{[^}]*\}\n", open(os.path.join(BASE, "_tools", "build_home.py"), encoding="utf-8").read(), re.S)
    s = s.replace("</style>", PAGE_CSS + sf.CSS + CSS + (faq_css.group(0) if faq_css else "") + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>',
               '<div class="breadcrumb"><a href="/">CarStats.ie</a> / <a href="/buying-tools/">Buying Tools</a> / Motor Tax Calculator</div>', s, count=1, flags=re.S)
    lead = "Annual, half-year and quarterly motor tax for a private car in Ireland, based on CO2 or engine size. Rates for 2027 are the same as in 2026."
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)', lambda m: m.group(1) + h1 + m.group(2) + lead + m.group(3), s, count=1, flags=re.S)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s)
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    s = s[:start] + body + "\n  " + s[end:]
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s, count=1, flags=re.S)
    s = s.replace("</body>", js + "</body>", 1)
    out = os.path.join(BASE, PATH.strip("/"), "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    print("built", PATH)


if __name__ == "__main__":
    build()
