"""
CarStats.ie | Key figures written into the page HTML at build time.

The native dashboards draw their charts with JavaScript, which search engines
may not run. This module turns the same JSON data into plain HTML: KPI cards
(replaced by the script once it loads), a short summary in words and small
tables of the top makes, models and counties. The tables also give readers
the numbers behind the charts.
"""

from html import escape

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
SHORT = [m[:3] for m in MONTHS]

CSS = """
  .cv-figs { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 18px; margin-top: 10px; }
  .cv-figs h3 { font-size: 13px; font-weight: 600; color: #e8eaed; margin: 0 0 6px; }
  .cv-summary { font-size: 14px; line-height: 1.6; color: #c9d1d9; margin: 4px 0 0; max-width: 900px; }
  #key-figures .cv-summary { max-width: none; border-left: 3px solid #338ced; background: rgba(51,140,237,.07); border-radius: 0 10px 10px 0; padding: 12px 16px; margin: 8px 0 18px; }
  #key-figures h3 .cv-h-link { color: inherit; text-decoration: none; }
  #key-figures h3 .cv-h-link::after { content: " →"; color: #58a6ff; }
  #key-figures h3 .cv-h-link:hover { color: #58a6ff; text-decoration: underline; text-underline-offset: 3px; }
  #key-figures .cv-summary a { color: #58a6ff; white-space: nowrap; }
  .cv-table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
  .cv-table th { text-align: right; font-weight: 500; color: #8b949e; padding: 4px 6px; border-bottom: 1px solid #2a2f38; }
  .cv-table th:nth-child(-n+2), .cv-table td:nth-child(-n+2) { text-align: left; }
  .cv-table td { text-align: right; padding: 4px 6px; border-bottom: 1px solid #1f242c; color: #c9d1d9; }
  .cv-table td:first-child { color: #8b949e; width: 22px; }
  .cv-table a { color: #c9d1d9; text-decoration: none; border-bottom: 1px dotted #444c56; }
  .cv-table a:hover { color: #fff; border-bottom-color: #4f8cff; }
"""


SOURCE_SIMI = ('<p class="src-line" style="max-width:1400px;margin:20px auto 0;padding:0 4px;font-size:13px;line-height:1.5;color:#8b949e">'
               'Source: <a href="https://stats.simi.ie/" target="_blank" rel="noopener" style="color:#8b949e;text-decoration:underline">SIMI</a> '
               '(Society of the Irish Motor Industry) registration statistics. Updated monthly. '
               'Registrations include cars registered by dealers before they are sold: '
               '<a href="/about-the-data/" style="color:#8b949e;text-decoration:underline">about the data</a>.</p>')


def chg(v):
    """A +/- percentage change coloured green or red, for tables."""
    if v is None:
        return "–"
    col = "#3fb950" if v > 0 else "#f85149" if v < 0 else "#8b949e"
    return f'<span style="color:{col}">{v:+.1f}%</span>'


def fmt(n):
    return f"{n:,}"


def pct(a, b):
    return a / b * 100 if b else 0.0


KEEP_UPPER = {"BMW", "BYD", "MG", "DS", "GWM", "KGM", "LEVC", "MAN", "DAF", "LDV", "JAC", "NIO"}


def nice(name):
    """TOYOTA -> Toyota, LAND ROVER -> Land Rover, BMW stays BMW. For prose only."""
    if not name.isupper():
        return name
    return " ".join(w if (w in KEEP_UPPER or any(ch.isdigit() for ch in w)) else w.title() for w in name.split(" "))


def total_row(r):
    return sum(r[1:])


def months_of(monthly, year, last_m):
    return [r for r in monthly if r[0][:4] == str(year) and int(r[0][5:7]) <= last_m]


def period_words(year, last_m):
    return f"in {year}" if last_m == 12 else (f"from January to {MONTHS[last_m - 1]} {year}" if last_m > 1 else f"in January {year}")


def period_short(year, last_m):
    return f"Full year {year}" if last_m == 12 else f"Jan to {SHORT[last_m - 1]} {year}"


def facts(monthly, engines, year, last_m=None):
    """Totals for a year to its latest month (or to last_m), against the same months a year earlier."""
    if last_m is None:
        last_m = max(int(r[0][5:7]) for r in monthly if r[0][:4] == str(year))
    cur_rows, prev_rows = months_of(monthly, year, last_m), months_of(monthly, int(year) - 1, last_m)
    cur, prev = sum(map(total_row, cur_rows)), sum(map(total_row, prev_rows))
    ev_i = engines.index("Electric") + 1
    ev, ev_prev = sum(r[ev_i] for r in cur_rows), sum(r[ev_i] for r in prev_rows)
    latest = cur_rows[-1] if cur_rows else [f"{year}-{last_m:02d}"] + [0] * len(engines)
    return dict(year=int(year), last_m=last_m, cur=cur, prev=prev, change=pct(cur - prev, prev) if prev else None,
                ev_share=pct(ev, cur), ev_share_prev=pct(ev_prev, prev) if prev else None,
                latest_ym=latest[0], latest=total_row(latest))


def kpi_cards(f, top):
    """Same markup as the page script, so the first paint already shows the numbers."""
    def card(label, value, note, d=None):
        if d is None:
            dd = f'<div class="d">{note}</div>'
        else:
            dd = f'<div class="d {"up" if d >= 0 else "down"}">{"▲" if d >= 0 else "▼"} {abs(d):.1f}% {note}</div>'
        return f'<div class="cv-kpi"><div class="l">{label}</div><div class="v">{value}</div>{dd}</div>'
    partial = f["last_m"] != 12
    ym = f["latest_ym"]
    return "".join([
        card("Registrations YTD" if partial else f"Registrations {f['year']}", fmt(f["cur"]),
             f"vs {'same months ' if partial else ''}{f['year'] - 1}", f["change"]),
        card("Top make", escape(nice(top[0][0])) if top else "–", f"{fmt(total_row(top[0]))} registrations" if top else ""),
        card("Electric share", f"{f['ev_share']:.1f}%", period_short(f["year"], f["last_m"])),
        card("Latest month", fmt(f["latest"]), f"{SHORT[int(ym[5:7]) - 1]} {ym[:4]}"),
    ])


def summary(f, makes, counties, subject, verb):
    """A few plain sentences. subject: 'new cars', verb: 'were registered in Ireland'."""
    p = period_words(f["year"], f["last_m"])
    s = [f"{p[0].upper() + p[1:]}, {fmt(f['cur'])} {subject} {verb}"]
    if f["change"] is not None:
        same = "the same months of " if f["last_m"] != 12 else ""
        word = "more" if f["change"] >= 0 else "fewer"
        s[0] += f", {abs(f['change']):.1f}% {word} than in {same}{f['year'] - 1}"
    s[0] += "."
    if makes:
        lead = makes[0]
        s.append(f"{escape(nice(lead[0]))} was the top make with "
                 f"{fmt(total_row(lead))} registrations ({pct(total_row(lead), f['cur']):.1f}%)"
                 + (f", followed by {escape(nice(makes[1][0]))} and {escape(nice(makes[2][0]))}." if len(makes) > 2 else "."))
    ev = f"Electric vehicles made up {f['ev_share']:.1f}% of the total"
    if f["ev_share_prev"] is not None:
        ev += f", against {f['ev_share_prev']:.1f}% a year earlier"
    s.append(ev + ".")
    if counties:
        c = counties[0]
        s.append(f"{escape(c[0])} accounted for {pct(total_row(c), f['cur']):.1f}% of {subject}.")
    return " ".join(s)


def table(title, rows, total, n, ev_index, link=None, href=None):
    """Rank, name, registrations, share of total, electric share within the row. link(name) -> href or None."""
    body = []
    for i, r in enumerate(rows[:n], 1):
        t = total_row(r)
        row_href = link(r[0]) if link else None
        name = f'<a href="{row_href}">{escape(r[0])}</a>' if row_href else escape(r[0])
        body.append(f"<tr><td>{i}</td><td>{name}</td><td>{fmt(t)}</td>"
                    f"<td>{pct(t, total):.1f}%</td><td>{pct(r[ev_index], t):.1f}%</td></tr>")
    head = f'<a class="cv-h-link" href="{href}">{escape(title)}</a>' if href else escape(title)
    return (f'<div><h3>{head}</h3><table class="cv-table"><thead><tr><th>#</th><th>Name</th>'
            f'<th>Registrations</th><th>Share</th><th>Electric</th></tr></thead><tbody>{"".join(body)}</tbody></table></div>')


def card(heading, text, tables):
    return (f'<div class="cv-card wide" id="key-figures"><h2>{escape(heading)}</h2>'
            + (f'<p class="cv-summary">{text}</p>' if text else "") + f'<div class="cv-figs">{"".join(tables)}</div><div style="height:6px"></div></div>')


def meta_lead(f, subject, verb):
    ch = f" ({f['change']:+.1f}% on {f['year'] - 1})" if f["change"] is not None else ""
    return f"{fmt(f['cur'])} {subject} {verb} {period_words(f['year'], f['last_m'])}{ch}."


def index_years_json(entries, year, last_m, base, min_prev=0, logos=False, ev_col=None, first_year=2010, pop=None):
    """Per-year numbers for the /make/ and /county/ tables, read by share-tools.js (year picker, CSV).

    entries: [(name, slug, new_monthly, used_monthly, has_logo)], monthly rows [ym, engine1..engineN].
    For the latest year the months run to last_m and the change is on the same months a year earlier.
    Returns a <script type="application/json" id="idx-data"> tag.
    """
    import json as _json
    ev_col = ev_col if ev_col is not None else len(entries[0][2][0]) - 1 if entries and entries[0][2] else 6   # last engine column = Electric

    def tot(mon, y, lm, col=None):
        return sum((r[col] if col else sum(r[1:])) for r in mon if r[0][:4] == str(y) and int(r[0][5:]) <= lm)
    years = {}
    for y in range(first_year, year + 1):
        lm = last_m if y == year else 12
        rows = []
        for i, (_, _, mn, mu, _) in enumerate(entries):
            a, b, e, u = tot(mn, y, lm), tot(mn, y - 1, lm), tot(mn, y, lm, ev_col), tot(mu, y, lm)
            if a or u:
                rows.append([i, a, b, e, u])
        if rows:
            years[str(y)] = rows
    meta = {"cur": year, "lastM": last_m, "base": base, "minPrev": min_prev, "logos": logos,
            "items": [[n, s, 1 if lg else 0] for n, s, _, _, lg in entries], "years": years}
    if pop:
        meta["pop"] = [pop.get(n) for n, _, _, _, _ in entries]
    return '<script type="application/json" id="idx-data">' + _json.dumps(meta, separators=(",", ":")) + "</script>"


def cite_line(title, url, year):
    """Closes a source note and adds a ready-made reference with the licence (reports)."""
    from html import escape as _e
    return ('</p>\n<p class="rp-src"><b>How to cite:</b> CarStats.ie (' + str(year) + '). ' + _e(title) + '. ' + _e(url)
            + '. Licence: <a href="/about/#using-the-figures">CC BY 4.0</a>, credit CarStats.ie.</p>')
