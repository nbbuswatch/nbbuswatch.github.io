"""Build one static page per route (route/<id>/), a route index (route/), sitemap.xml and robots.txt.

Plain HTML with the figures baked in, so Google can read them and people searching
"B1 bus cancelled" land on the right page. Figures refresh live from data/routes.json in the browser.
Run: python tools/build_route_pages.py   (the collect workflow runs it every cycle)
"""
import html
import csv
import gzip
import json, os, re
from urllib.parse import quote
from datetime import date, datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://nbbuswatch.github.io"
OUT = os.path.join(ROOT, "route")


def load(p):
    with open(os.path.join(ROOT, p)) as f:
        return json.load(f)


def slug(r):
    return re.sub(r"[^a-z0-9]+", "-", r.lower()).strip("-")


def nice_date(d, plus=0):
    y, m, dd = map(int, d.split("-"))
    return date.fromordinal(date(y, m, dd).toordinal() + plus).strftime("%-d %b %Y")


def nice_time(t):
    h, m = map(int, t.split(":"))
    h %= 24
    return f"{(h % 12) or 12}:{m:02d}{'am' if h < 12 else 'pm'}"


def sort_key(r):
    m = re.match(r"([A-Z]*)(\d+)(.*)", r)
    return (m.group(1), int(m.group(2)), m.group(3)) if m else (r, 0, "")


MIN_TRIPS = 50          # below this, warn that figures are early and jumpy
PART_DAYS = {"2026-11-26": "part day"}


def trip_dt(d, t):
    """Service date + GTFS time (may be past 24:00) -> naive Sydney datetime."""
    h, m = map(int, t.split(":")[:2])
    y, mo, dd = map(int, d.split("-"))
    return datetime(y, mo, dd) + timedelta(hours=h, minutes=m)


def one_in(sched, cxl):
    """Plain-English rate: 'about 1 in 7 trips'."""
    if not sched:
        return "no trips yet"
    if not cxl:
        return "none cancelled"
    n = max(1, round(sched / cxl))
    return "every trip" if n == 1 else f"about 1 in {n} trips"


def one_in_short(sched, cxl):
    if not sched or not cxl:
        return "–" if not sched else "none"
    n = max(1, round(sched / cxl))
    return f"1 in {n}"


PLANNED_FROM = "2026-12-22"   # same as collector.py


def planned_keys():
    """(service_date, trip_id) of Keolis trips cancelled for a planned event / road closure (data/planned.csv).
    They're treated as not timetabled, the same as the main figures."""
    try:
        with open(os.path.join(ROOT, "data", "planned.csv"), newline="") as f:
            return {(r["service_date"], r["trip_id"]) for r in csv.DictReader(f)
                    if r.get("op") == "KD" and r["service_date"] >= PLANNED_FROM}
    except OSError:
        return set()


def load_today(now):
    """Today's timetable and cancellations, so today only counts buses due to have left already."""
    tt = {}
    try:
        tt = load("data/timetable_today.json")
    except OSError:
        pass
    today = tt.get("date") or now.date().isoformat()
    pk = planned_keys()
    sched = {}
    for rn, trips in (tt.get("routes") or {}).items():
        sched[rn] = [t[1] for t in trips if (today, t[0]) not in pk]
    cx = []
    try:
        with open(os.path.join(ROOT, "data", "cancellations.csv")) as f:
            for r in csv.DictReader(f):
                if r.get("school") or r.get("reinstated") or (r["service_date"], r["trip_id"]) in pk:
                    continue
                cx.append(r)
    except OSError:
        pass
    return today, sched, cx


_DAY_TRIPS = {}


def day_trips(d, today, now):
    """All trips that day as {route: [(time, headsign, first_stop, cancelled)]}, for the gap column."""
    if d in _DAY_TRIPS:
        return _DAY_TRIPS[d]
    out = {}
    fp = os.path.join(ROOT, "data", "history", "trips", f"{d}.csv.gz")
    if d == today:
        try:
            tt = load("data/timetable_today.json")
        except OSError:
            tt = {}
        cx, pk = set(), planned_keys()
        try:
            with open(os.path.join(ROOT, "data", "cancellations.csv")) as f:
                for r in csv.DictReader(f):
                    if r["service_date"] == d and not r.get("reinstated"):
                        cx.add(r["trip_id"])
        except OSError:
            pass
        for rn, trips in (tt.get("routes") or {}).items():
            out[rn] = [(t[1], t[2], t[3], t[0] in cx) for t in trips if (d, t[0]) not in pk]
    elif os.path.exists(fp):
        with gzip.open(fp, "rt") as f:
            for r in csv.DictReader(f):
                out.setdefault(r["route"], []).append((r["start"], r["headsign"], r["first_stop"], r["cancelled"] == "1"))
    for v in out.values():
        v.sort(key=lambda x: trip_dt("2000-01-01", x[0]))
    _DAY_TRIPS[d] = out
    return out


def wait_gap(rid, d, t, to, today, now):
    """How long people actually waited: last bus that ran before this one to the next that ran after,
    same direction (same destination and first stop). '' if we can't tell."""
    trips = day_trips(d, today, now).get(rid) or []
    me = next((x for x in trips if x[0] == t and x[1] == to), None)
    if not me:
        return ""
    # From 7 Dec 2026 any bus on the route from the same first stop counts, whatever its destination
    # (matches collector.find_gaps); before that, same destination and first stop.
    same = [x for x in trips if x[2] == me[2] and (d >= "2026-12-07" or x[1] == me[1])]
    before = [x for x in same if x[0] < t and not x[3]]
    after = [x for x in same if x[0] > t and not x[3]]
    if (not before and not after) or d in PART_DAYS:
        return ""  # a one-off part trip, or a part-tracked day: no honest gap to show
    if not after:   # last of its kind that day: say so rather than a bare dash
        return f"{nice_time(before[-1][0])}, then none later that day"
    if not before:  # first of its kind that day
        b = after[0][0]
        if d == today and trip_dt(d, b) > now:
            return f"none earlier, next {nice_time(b)} (still to come)"
        return f"none earlier, next {nice_time(b)}"
    a, b = before[-1][0], after[0][0]
    if d == today and trip_dt(d, b) > now:
        return f"{nice_time(a)} → {nice_time(b)} (still to come)"
    mins = int((trip_dt(d, b) - trip_dt(d, a)).total_seconds() // 60)
    return f"{nice_time(a)} → {nice_time(b)} ({mins} min)"


def wait_cell(w):
    """'8:33am → 8:47am (14 min)' -> '<b>14 min</b>' with the times on a small second line."""
    if not w:
        return "–"
    if w.endswith(")") and " (" in w:
        times, mins = w[:-1].rsplit(" (", 1)
        return f"<b>{html.escape(mins)}</b><span class=w2>{html.escape(times)}</span>"
    return html.escape(w)


CSS = """:root{color-scheme:light dark;--bg:#f6f6f4;--card:#fff;--t:#191919;--t2:#666;--b:#e2e2e2;--a:#1a5fb4;--o:#b86e00}
@media (prefers-color-scheme:dark){:root{--bg:#111;--card:#191919;--t:#efefef;--t2:#9c9c9c;--b:#2e2e2e;--a:#78aeed;--o:#e0a030}}
.bwb.hi{fill:var(--o)}.ck .sw.hi{background:var(--o)}
.cxd{display:inline-block;min-width:18px;height:18px;line-height:18px;border-radius:9px;font-size:11px;font-weight:800;margin-left:6px;padding:0 5px;text-align:center;vertical-align:1px}
.cxd.c0{background:color-mix(in srgb,var(--a) 16%,transparent);color:var(--a)}.cxd.c1{background:color-mix(in srgb,var(--o) 25%,transparent);color:var(--o)}.cxd.c2{background:var(--o);color:#fff}
@font-face{font-family:Inter;src:url(/fonts/inter-var-latin.woff2) format("woff2");font-weight:100 900;font-display:swap}
body{margin:0;background:var(--bg);color:var(--t);font:15px/1.45 Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;-webkit-font-smoothing:antialiased}
main{max-width:1080px;margin:0 auto;padding:16px}a{color:inherit;text-decoration:underline;text-decoration-style:dotted;text-underline-offset:3px}h1{font-size:24px;line-height:1.2;margin:8px 0}
.ic{width:1.1em;height:1.1em;vertical-align:-.18em;flex:none;display:inline-block}
.tag{font-size:13px;color:var(--t2);margin:0 0 4px}.tag .s{display:none}@media(max-width:600px){.tag .l{display:none}.tag .s{display:inline}.site{font-size:19px}}
.chart{background:var(--card);border:1px solid var(--b);border-radius:12px;padding:10px 10px 4px;margin:8px 0}.chart svg{width:100%;height:auto;display:block}
.bwc{touch-action:pan-y;outline:none;-webkit-tap-highlight-color:transparent;cursor:crosshair}.bwc:focus-visible{outline:2px solid var(--a);outline-offset:2px;border-radius:6px}
.bwax{font-size:13px;fill:var(--t2);font-variant-numeric:tabular-nums}.bwb{fill:var(--a);transition:opacity .15s}.bwb.part{fill-opacity:.4;stroke:var(--a);stroke-width:1.2;stroke-dasharray:3 2}
.hov .d:not(.on) .bwb{opacity:.32}.d.on .hit{fill:var(--t);fill-opacity:.05}.bwshade{fill:var(--t2);opacity:.08}
.bwavg{stroke:var(--t2);stroke-dasharray:4 4;stroke-width:1.2}.bwavgt{font-size:12px;font-weight:600;fill:var(--t2);paint-order:stroke;stroke:var(--card);stroke-width:4px;stroke-linejoin:round}
.anim .bwb{transform-box:fill-box;transform-origin:50% 100%;animation:bwGrow .6s cubic-bezier(.2,.8,.2,1) both}@keyframes bwGrow{from{transform:scaleY(0)}}
.bwtip{position:absolute;pointer-events:none;background:var(--card);border:1px solid var(--b);border-radius:10px;padding:8px 11px;font-size:13px;line-height:1.4;box-shadow:0 6px 20px rgba(0,0,0,.14);display:none;z-index:3;max-width:min(270px,92%)}
.bwtip .tt{color:var(--t2);font-size:12px}.bwtip .tv{font-size:18px;font-weight:700;font-variant-numeric:tabular-nums}.bwtip .ts{color:var(--t2)}
.ck{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12px;color:var(--t2);margin:4px 2px 4px}.ck span{display:inline-flex;align-items:center;gap:6px}.ck .sw{width:10px;height:10px;border-radius:3px;background:var(--a);display:inline-block}.ck .sw.p{opacity:.4}.ck .sw.w{background:var(--t2);opacity:.2}
.sub{color:var(--t2);font-size:14px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:16px 0}
.box{background:var(--card);border:1px solid var(--b);border-radius:12px;padding:12px}
.big{font-size:26px;font-weight:650;line-height:1.15;font-variant-numeric:tabular-nums}.lbl{font-size:13px;color:var(--t2)}\n@media (max-width:420px){.grid{grid-template-columns:1fr 1fr}.grid .box:first-child{grid-column:1/-1}.big{font-size:22px}}\nhtml,body{overflow-x:hidden}h1,h2,p{overflow-wrap:anywhere}td,th{white-space:nowrap}td:last-child,th:last-child{white-space:normal}h2{font-size:20px;margin:20px 0 8px}\n.note{background:var(--card);border:1px solid var(--b);border-left:4px solid #e5a50a;border-radius:10px;padding:10px 12px;font-size:14px;margin:12px 0}\n.up td{color:var(--t2)}\n.cx{font-size:14px}.cx td,.cx th{padding:8px 6px}.cx td{white-space:normal}.cx td:first-child,.cx td:nth-child(2){white-space:nowrap}
table{width:100%;border-collapse:collapse;background:var(--card);border-radius:12px;overflow:hidden;font-size:15px}
td,th{padding:8px 10px;border-bottom:1px solid var(--b);text-align:left}th{font-size:13px;color:var(--t2)}
.btn{display:block;text-align:center;background:var(--t);color:var(--card);text-decoration:none;font-weight:700;padding:12px;border-radius:99px;margin:16px 0}.btn.alt{background:var(--card);color:var(--t);border:1.5px solid var(--t);margin-top:-6px}
.chips a{display:inline-block;margin:4px;padding:6px 12px;border:1px solid var(--b);border-radius:20px;background:var(--card);text-decoration:none;font-weight:600}.chips a:hover{border-color:var(--a);color:var(--a)}
.homebar{display:flex;align-items:center;gap:10px;margin:0 0 8px}.homebtn{display:inline-flex;align-items:center;gap:6px;min-height:44px;padding:0 16px;border-radius:99px;background:var(--a);color:#fff!important;font-weight:700;text-decoration:none;font-size:15px}
.site{display:flex;align-items:center;gap:10px;font-size:21px;font-weight:700;color:var(--t);text-decoration:none;margin:0 0 2px}.site img{width:36px;height:36px;border-radius:50%}
.tabs{position:sticky;top:0;z-index:5;display:flex;gap:4px;margin:10px -16px 12px;padding:6px 10px;background:var(--card);border-top:1px solid var(--b);border-bottom:3px solid #d93636;box-shadow:0 2px 8px rgba(0,0,0,.08)}
.tabs a{flex:1 1 0;min-width:0;display:flex;flex-direction:column;align-items:center;gap:2px;padding:7px 2px 6px;border-radius:12px;color:var(--t);text-decoration:none;white-space:nowrap}
.tabs .ti{line-height:1;display:flex}.tabs .ti .ic{width:22px;height:22px;vertical-align:0}.tabs .tl{font-size:13px;font-weight:700;letter-spacing:-.01em}.tabs a:hover{background:var(--b)}
@media (max-width:370px){.tabs .tl{font-size:11.5px}.tabs .ti .ic{width:20px;height:20px}}
@media (min-width:900px){.tabs{justify-content:center;gap:8px}.tabs a{flex:0 1 150px}}
.w2{display:block;font-size:12px;color:var(--t2);white-space:nowrap}
.faq h3{font-size:15px;margin:14px 0 4px}.faq p{margin:0 0 4px;color:var(--t2);font-size:14px;line-height:1.45}"""

GC = ('<script data-goatcounter="https://nbbuswatch.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>'
      '<script src="/assets/zipbus.js?v=7" defer></script>')   # the little bus drives on these pages too (2 Jan 2027, owner asked)


def day_chart(daily, today):
    """Bars of trips cancelled each day, last 14 days, drawn as plain SVG so it works with no script.
    assets/bwchart.js then adds the grow-in and hover/tap tooltips (17 Dec 2026): each day is a
    <g class="d" data-tip="date|value|detail"> holding a full-height hit rect and its bar."""
    rows = daily[-14:]
    if len(rows) < 2:
        return ""
    W, H, L, B, T = 640, 200, 34, 24, 26
    full = [x[2] for x in rows if x[0] != today and x[0] not in PART_DAYS]
    avg = sum(full) / len(full) if full else None
    vmax = max([4] + [x[2] for x in rows] + ([avg] if avg else []))
    step = 1 if vmax <= 4 else 2 if vmax <= 10 else 5 if vmax <= 25 else 10 if vmax <= 50 else 25 if vmax <= 125 else 50 if vmax <= 250 else 100
    top = int(-(-vmax // step) * step)
    bw = (W - L - 4) / len(rows)
    y = lambda v: (H - T - B) * v / top
    g = []
    for v in range(0, top + 1, step):
        yy = H - B - y(v)
        g.append(f'<line x1="{L}" x2="{W - 4}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="var(--b)"/>'
                 f'<text x="{L - 6}" y="{yy + 4:.1f}" text-anchor="end" class="bwax">{v}</text>')
    for i, x in enumerate(rows):
        d, sch, c = x[0], x[1], x[2]
        wk = date.fromisoformat(d).weekday() >= 5
        if wk:
            g.append(f'<rect x="{L + i * bw:.1f}" y="{T}" width="{bw:.1f}" height="{H - T - B}" class="bwshade"/>')
    for i, x in enumerate(rows):
        d, sch, c = x[0], x[1], x[2]
        w = min(30, bw - 6)
        x0 = L + i * bw + (bw - w) / 2
        h = y(c)
        dt_ = date.fromisoformat(d)
        lbl = dt_.strftime("%A ") + str(dt_.day) + dt_.strftime(" %b") + (" so far" if d == today else "")
        pc = f" ({100 * c / sch:.1f}%)" if sch else ""
        tip = f"{lbl}|{c} cancelled|of {sch} trips due{pc}" + (f"|{PART_DAYS[d]}" if d in PART_DAYS else "")
        title = f"{lbl}: {c} of {sch} trips cancelled"
        part = " part" if d == today else (" hi" if avg is not None and c > avg else "")   # above-average days in orange (24 Dec 2026)
        gg = [f'<g class="d" data-tip="{html.escape(tip)}"><title>{html.escape(title)}</title>'
              f'<rect class="hit" x="{L + i * bw:.1f}" y="0" width="{bw:.1f}" height="{H}" fill="transparent"/>']
        if c:
            r = min(4, w / 2, h)
            yt = H - B - h
            gg.append(f'<path class="bwb{part}" y="{yt:.1f}" d="M{x0:.1f},{H - B}V{yt + r:.1f}Q{x0:.1f},{yt:.1f} {x0 + r:.1f},{yt:.1f}'
                      f'H{x0 + w - r:.1f}Q{x0 + w:.1f},{yt:.1f} {x0 + w:.1f},{yt + r:.1f}V{H - B}Z"/>')
        gg.append("</g>")
        g.append("".join(gg))
        if i % 2 == (len(rows) - 1) % 2:
            g.append(f'<text x="{x0 + w / 2:.1f}" y="{H - 6}" text-anchor="middle" class="bwax">{dt_.day}/{dt_.month}</text>')
    if avg is not None:
        ay = H - B - y(avg)
        a_txt = f"{avg:.1f}" if avg < 10 else f"{avg:.0f}"
        a_lbl = f"Avg {a_txt} a day"
        lx = W - 4 - len(a_lbl) * 6.7 - 6   # label above the plot, top right, so it never covers a bar (24 Dec 2026)
        g.append(f'<line class="bwavg" x1="{L}" x2="{W - 4}" y1="{ay:.1f}" y2="{ay:.1f}"/>'
                 f'<line class="bwavg" x1="{lx - 16:.1f}" x2="{lx - 2:.1f}" y1="10" y2="10"/>'
                 f'<text class="bwavgt" x="{W - 4}" y="14" text-anchor="end">{a_lbl}</text>')
    key = ('<p class="ck"><span><i class="sw"></i>' + ("Average or below</span><span><i class=\"sw hi\"></i>Above average" if avg is not None else "Cancelled") + '</span>'
           + ('<span><i class="sw p"></i>Today so far</span>' if rows[-1][0] == today else "")
           + '<span><i class="sw w"></i>Weekend</span><span>Tap or hover a bar for that day</span></p>')
    return (f'<div class="chart" data-bw><svg class="bwc" viewBox="0 0 {W} {H}" role="img" aria-label="Trips cancelled each day, last {len(rows)} days">'
            + "".join(g) + "</svg>" + key + "</div>")


def head(title, desc, url, image=None):
    t, d = html.escape(title), html.escape(desc)
    img = image or f"{SITE}/icons/facebook-cover.png"
    return f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{t}</title><meta name="description" content="{d}"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Northern Beaches Bus Watch">
<meta property="og:title" content="{t}"><meta property="og:description" content="{d}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{html.escape(img)}"><meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/icons/icon-192.png">
<style>{CSS}</style></head><body><main>
<a class="site" href="/" style="text-decoration:none"><img src="/icons/icon-192.png" alt="">Northern Beaches Bus Watch</a>
<p class="tag"><span class="l">Independent tracking of cancelled and late buses on the Northern Beaches and Lower North Shore, worked out from Keolis's own live data, published by Transport for NSW.</span><span class="s">Independent tracking of cancelled and late local buses.</span></p>
<nav class="tabs"><a href="/#home"><span class="ti" aria-hidden="true"><svg class="ic" aria-hidden="true"><use href="/assets/icons.svg#house"/></svg></span><span class="tl">Home</span></a><a href="/#next"><span class="ti" aria-hidden="true"><svg class="ic" aria-hidden="true"><use href="/assets/icons.svg#bus"/></svg></span><span class="tl">Next bus</span></a><a href="/#near"><span class="ti" aria-hidden="true"><svg class="ic" aria-hidden="true"><use href="/assets/icons.svg#map-pin"/></svg></span><span class="tl">Near me</span></a><a href="/#school"><span class="ti" aria-hidden="true"><svg class="ic" aria-hidden="true"><use href="/assets/icons.svg#backpack"/></svg></span><span class="tl">School</span></a><a href="/#alerts"><span class="ti" aria-hidden="true"><svg class="ic" aria-hidden="true"><use href="/assets/icons.svg#bell"/></svg></span><span class="tl">Alerts</span></a><a href="/#report"><span class="ti" aria-hidden="true"><svg class="ic" aria-hidden="true"><use href="/assets/icons.svg#message-square-warning"/></svg></span><span class="tl">Report</span></a></nav>"""


def adjusted(rid, r, now, today, t_sched, t_cx):
    """Route figures with today's not-yet-due trips taken out.

    The feed lists the whole day's timetable and cancels some trips hours ahead, so counting them
    early made the page say buses were 'cancelled' before they were due. Here today only counts
    buses due to have left by now; later cancellations are listed separately as 'cancelled ahead'.
    """
    a = dict(r["all"])
    daily = [list(x) for x in r.get("daily", [])]
    for x in daily:   # totals skip part-tracked days (as posts do); the day still shows, labelled, in the table
        if x[0] in PART_DAYS:
            a["scheduled"] -= x[1]
            a["cancelled"] -= x[2]
    mine = [c for c in t_cx if c["route"] == rid]
    upcoming = sorted(([c["service_date"], c["start_time"], c["headsign"]] for c in mine
                       if trip_dt(c["service_date"], c["start_time"]) > now), key=lambda x: trip_dt(x[0], x[1]))
    if today in t_sched or any(x[0] == today for x in daily):
        due = [t for t in t_sched.get(rid, []) if trip_dt(today, t) <= now]
        cx_due = sum(1 for c in mine if c["service_date"] == today and trip_dt(today, c["start_time"]) <= now)
        for x in daily:
            if x[0] == today:
                a["scheduled"] += len(due) - x[1]
                a["cancelled"] += cx_due - x[2]
                x[1], x[2] = len(due), cx_due
        if daily and daily[-1][0] == today and daily[-1][1] == 0:
            daily.pop()  # nothing due yet today: no row
    a["scheduled"], a["cancelled"] = max(a["scheduled"], 0), max(a["cancelled"], 0)
    missed = [x for x in r.get("recent", []) if trip_dt(x[0], x[1]) <= now]
    return a, daily, upcoming, missed


def month_table(daily, today):
    """Month by month for this route (28 Dec 2026): finished days only, part-tracked days left out."""
    mons = {}
    for x in daily:
        if x[0] == today or x[0] in PART_DAYS:
            continue
        m = mons.setdefault(x[0][:7], [0, 0, 0])
        m[0] += x[1]; m[1] += x[2]; m[2] += 1
    if not mons:
        return ""
    rows = "".join(
        f"<tr><td>{datetime.fromisoformat(k + '-15').strftime('%B %Y')}"
        f"{' <span class=lbl>(so far)</span>' if k == today[:7] else ''}</td>"
        f"<td>{s:,}</td><td>{c:,}</td><td>{one_in_short(s, c)}</td></tr>"
        for k, (s, c, n) in sorted(mons.items(), reverse=True))
    return ('<h2>Month by month</h2><p class="sub">Trips due and cancelled each calendar month, finished days only.</p>'
            f'<table><tr><th>Month</th><th>Due</th><th>Cancelled</th><th>Rate</th></tr>{rows}</table>')


def route_page(rid, r, since, updated, now, today, t_sched, t_cx):
    a, daily, upcoming, missed = adjusted(rid, r, now, today, t_sched, t_cx)
    d30 = dict(r.get("d30", r["all"]))
    for x in r.get("daily", []):   # on-time also skips part-tracked days
        in30 = (datetime.fromisoformat(today) - datetime.fromisoformat(x[0])).days < 30
        if x[0] in PART_DAYS and in30 and len(x) >= 5 and d30.get("observed"):
            d30["observed"] -= x[3]
            d30["ontime"] = d30.get("ontime", 0) - (x[3] - x[4])
            d30["ontime_pct"] = round(100 * d30["ontime"] / d30["observed"], 1) if d30["observed"] > 0 else 0
    url = f"{SITE}/route/{slug(rid)}/"
    rate = one_in(a["scheduled"], a["cancelled"])
    title = f"Route {rid} bus cancellations & delays today | Northern Beaches Bus Watch"
    desc = (f"Is the {rid} bus cancelled? {a['cancelled']} of {a['scheduled']} Keolis route {rid} trips cancelled "
            f"({rate}) since {since}. Live, independent tracking from Transport for NSW data.")
    days = "".join(
        f"<tr><td>{'Today so far' if dd == today else nice_date(dd)[:-5]}"
        f"{' <span class=lbl>(' + PART_DAYS[dd] + ')</span>' if dd in PART_DAYS else ''}</td>"
        f"<td>{s}</td><td>{c}</td><td>{one_in_short(s, c)}</td></tr>"
        for dd, s, c, *_ in reversed(daily[-14:])) or '<tr><td colspan="4">No trips due yet.</td></tr>'

    def when(d, t):
        p = int(t.split(":")[0]) // 24
        dd = nice_date(d, p)[:-5]  # no year: keeps the table narrow enough for phones
        if d == today and not p:
            dd = "Today"
        if p:  # after midnight: counted in the previous day's figures, so say so
            dd += f'<br><span class=lbl>({nice_date(d)[:-5]} night bus)</span>'
        return dd

    ahead = "".join(f"<tr><td>{when(d, t)}</td><td>{nice_time(t)}</td><td>{html.escape(to)}</td></tr>"
                    for d, t, to in upcoming[:10])
    ahead_block = (f"""<h2>Already cancelled – still to come</h2>
<p class="sub">Transport for NSW has cancelled these {html.escape(rid)} trips in advance. Don't wait for them.</p>
<table class="up"><tr><th>Date</th><th>Was due to leave</th><th>Towards</th></tr>{ahead}</table>""" if ahead else "")
    shown = missed[:10]
    recent = "".join(
        f"<tr><td>{when(dd, t)}</td><td>{nice_time(t)}</td><td>{html.escape(to)}</td>"
        f"<td>{wait_cell(wait_gap(rid, dd, t, to, today, now))}</td></tr>"
        for dd, t, to in shown) or '<tr><td colspan="4">No cancellations recorded yet.</td></tr>'
    dmap = {x[0]: (x[1], x[2]) for x in daily}
    ran_lines = []
    for dd in sorted({x[0] for x in shown}, reverse=True):
        if dd in dmap and dmap[dd][0]:
            s_, c_ = dmap[dd]
            lbl = "Today so far" if dd == today else nice_date(dd)[:-5]
            ran_lines.append(f"<b>{lbl}:</b> {s_ - c_} of {s_} trips ran, {c_} cancelled")
    ran_note = (f'<div class="note">{"<br>".join(ran_lines)}</div>' if ran_lines else "")
    ontime = f"{d30['ontime_pct']}%" if d30.get("observed") else "n/a"
    early = (f'<div class="note"><b>Early days:</b> only {a["scheduled"]} {html.escape(rid)} trips tracked so far, '
             f'so one cancellation moves these figures a lot. They\'ll settle as more days come in.</div>'
             if a["scheduled"] < MIN_TRIPS else "")
    faq = route_faq(rid, a, daily, upcoming, d30, since, today, now)
    faq_html = "".join(f"<h3>{html.escape(q)}</h3><p>{html.escape(ans)}</p>" for q, ans in faq)
    ld = json.dumps({"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "name": title, "description": desc, "url": url, "dateModified": updated},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Northern Beaches Bus Watch", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Routes", "item": f"{SITE}/route/"},
            {"@type": "ListItem", "position": 3, "name": f"Route {rid}", "item": url}]},
        {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": ans}} for q, ans in faq]}]})
    share = share_url(rid)
    return head(title, desc, url, share) + f"""
<p class="sub"><a href="/">Northern Beaches Bus Watch</a> › <a href="/route/">Routes</a> › {html.escape(rid)}</p>
<h1>Route {html.escape(rid)} cancellations and delays</h1>
<p class="sub">Keolis Northern Beaches (Region 8), trips due to have left since {since}. School services and charters aren't counted.</p>
<div class="grid">
<div class="box"><div class="big">{a['cancelled']:,} cancelled</div><div class="lbl">out of {a['scheduled']:,} trips since {since}</div></div>
<div class="box"><div class="big">{rate.replace('about ', '').replace(' trips', '')}</div><div class="lbl">{'trips cancelled' if a['cancelled'] and a['scheduled'] else 'cancellation rate'}</div></div>
<div class="box"><div class="big">{ontime}</div><div class="lbl">left on time*</div></div></div>{early}
<a class="btn" href="/#route={quote(rid)}">Is the {html.escape(rid)} running now? Live times →</a>
<a class="btn alt" href="/#timetable={quote(rid)}">Today's {html.escape(rid)} timetable, tap a trip for its stop times</a>
<a class="btn alt" href="/#alerts={quote(rid)}">Get a phone alert when a {html.escape(rid)} is cancelled</a>
{ahead_block}
<h2>Recently cancelled {html.escape(rid)} trips</h2>
<p class="sub">Wait = from the bus before to the next {html.escape(rid)} that ran, at the first stop.</p>
{ran_note}
<table class="cx"><tr><th>Date</th><th>Was due</th><th>Towards</th><th>Wait</th></tr>{recent}</table>
<h2>Day by day</h2>
<p class="sub">Trips cancelled each day.</p>
{day_chart(daily, today)}
<table><tr><th>Date</th><th>Due</th><th>Cancelled</th><th>Rate</th></tr>{days}</table>
{month_table(daily, today)}
<h2>Common questions</h2>
<div class="faq">{faq_html}</div>
<p class="sub">Today only counts buses that were due to have left by the time the page was updated.
*On time = left its first stop no more than 59 seconds early or 5 minutes 59 seconds late (TfNSW definition), out of trips with live tracking.
Figures are calculated from Transport for NSW open data (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>); our figures <a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a>, checked about every 5 minutes. Cancellations and lateness are worked out from the live feed, which can contain errors
(<a href="/how-we-count/">how this is measured</a>). Independent, not affiliated with or endorsed by Keolis Downer or Transport for NSW. Page updated {now.strftime('%-d %b %Y, %-I:%M%p').replace('AM', 'am').replace('PM', 'pm')}.</p>
<p class="sub" style="font-size:11px">© 2026 <a href="/">Northern Beaches Bus Watch</a> · <a href="/vision/">Our vision</a></p>
</main><script type="application/ld+json">{ld}</script><script src="/assets/bwchart.js?v=20261225a" defer></script>{GC}</body></html>"""


def main():
    routes = load("data/routes.json")
    summ = load("data/summary.json")
    first = summ.get("first_date", "2026-11-26")
    while first in PART_DAYS:   # totals start at the first full day
        first = (datetime.fromisoformat(first) + timedelta(days=1)).date().isoformat()
    since = nice_date(first)
    updated = summ.get("updated", "")
    try:
        now = datetime.fromisoformat(updated).replace(tzinfo=None)
    except ValueError:
        now = datetime.now()
    today, t_sched, t_cx = load_today(now)
    try:
        share_images(routes, now, today)
    except Exception as e:   # never stop the route pages over this
        print("share images skipped:", e)
    ids = sorted((k for k in routes if re.match(r"^[A-Z]*\d", k)), key=sort_key)
    urls = [f"{SITE}/", f"{SITE}/route/", f"{SITE}/how-we-count/", f"{SITE}/vision/"]
    adj = {}
    for rid in ids:
        p = os.path.join(OUT, slug(rid))
        os.makedirs(p, exist_ok=True)
        adj[rid] = adjusted(rid, routes[rid], now, today, t_sched, t_cx)[0]
        page = route_page(rid, routes[rid], since, updated, now, today, t_sched, t_cx)
        with open(os.path.join(p, "index.html"), "w") as f:
            f.write(page)
        urls.append(f"{SITE}/route/{slug(rid)}/")
    worst = sorted(ids, key=lambda k: -(adj[k]["cancelled"] / adj[k]["scheduled"] if adj[k]["scheduled"] else 0))
    # Badge with how many of each route's trips were cancelled so far today (24 Dec 2026): blue 0, light orange 1-2, dark orange 3+
    tcx = {}
    for c in t_cx:
        if c["service_date"] == today and trip_dt(today, c["start_time"]) <= now:
            tcx[c["route"]] = tcx.get(c["route"], 0) + 1
    def badge(k):
        n = tcx.get(k, 0)
        return f'<span class="cxd {"c0" if n == 0 else "c1" if n < 3 else "c2"}" aria-label="{n} cancelled so far today">{n}</span>'
    chips = "".join(f'<a href="/route/{slug(k)}/">{html.escape(k)}{badge(k)}</a>' for k in ids)
    rows = "".join(f'<tr><td><a href="/route/{slug(k)}/">{html.escape(k)}</a></td><td>{adj[k]["cancelled"]:,} of {adj[k]["scheduled"]:,}</td>'
                   f'<td>{one_in_short(adj[k]["scheduled"], adj[k]["cancelled"])}</td></tr>' for k in worst if adj[k]["scheduled"] >= MIN_TRIPS)
    idx = head("Northern Beaches bus routes: cancellations by route | Bus Watch",
               f"Cancellations and delays for every Keolis Northern Beaches bus route (B1, 199, 100 and more), tracked since {since}.",
               f"{SITE}/route/") + f"""
<p class="sub"><a href="/">Northern Beaches Bus Watch</a> › Routes</p><h1>Cancellations by route</h1>
<p class="sub">Keolis Northern Beaches (Region 8), trips due to have left since {since}. School services and charters aren't counted.</p>
<div class="chips">{chips}</div><p class="sub">The number on each route is how many of its trips were cancelled so far today.</p><h2>Most cancelled routes</h2>
<table><tr><th>Route</th><th>Cancelled</th><th>Rate</th></tr>{rows}</table>
<p class="sub">Routes with at least {MIN_TRIPS} trips so far. Today only counts buses due to have left. Figures calculated from Transport for NSW open data (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>); our figures <a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a>. Worked out from the live feed, which can contain errors (<a href="/how-we-count/">how this is measured</a>). Independent; not affiliated with or endorsed by Keolis Downer or Transport for NSW.</p><p class="sub" style="font-size:11px">© 2026 <a href="/">Northern Beaches Bus Watch</a> · <a href="/vision/">Our vision</a></p></main>{GC}</body></html>"""
    with open(os.path.join(OUT, "index.html"), "w") as f:
        f.write(idx)
    lastmod = updated[:10] or date.today().isoformat()
    with open(os.path.join(ROOT, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "".join(f"<url><loc>{u}</loc><lastmod>{lastmod}</lastmod><changefreq>daily</changefreq></url>\n" for u in urls)
                + "</urlset>\n")
    with open(os.path.join(ROOT, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nDisallow: /admin/\nSitemap: {SITE}/sitemap.xml\n")
    try:
        how_we_count(since)
    except Exception as e:
        print("how-we-count page skipped:", e)
    try:
        home_seo_line(summ, now)
    except Exception as e:   # never stop the route pages over this
        print("home figure line skipped:", e)
    print(f"built {len(ids)} route pages")
    indexnow(urls)


def finished_days(r, today):
    """Whole days only (not today, not part-tracked days), oldest first."""
    return [x for x in r.get("daily", []) if x[0] < today and x[0] not in PART_DAYS]


def route_faq(rid, a, daily, upcoming, d30, since, today, now):
    """Plain questions and answers for a route page (25 Dec 2026). Shown on the page and given to search
    engines as FAQ data, so both always say the same thing. Grouped figures only."""
    at = now.strftime('%-I:%M%p').replace('AM', 'am').replace('PM', 'pm')
    t = next((x for x in daily if x[0] == today), None)
    ahead = sum(1 for d, *_ in upcoming if d == today)
    if t and t[1]:
        q1 = (f"At {at} on {nice_date(today)}, {t[2]} of the {t[1]} route {rid} trips due so far today had been cancelled."
              + (f" {ahead} more {'trip is' if ahead == 1 else 'trips are'} already cancelled for later today." if ahead else ""))
    else:
        q1 = f"No route {rid} trips were due yet at {at} on {nice_date(today)}."
    q1 += f" Live times on Bus Watch show each {rid} trip today, with cancelled trips in red."
    fd = finished_days({"daily": daily}, today)[-7:]
    s7, c7 = sum(x[1] for x in fd), sum(x[2] for x in fd)
    q2 = f"Since {since}, {a['cancelled']:,} of {a['scheduled']:,} route {rid} trips due were cancelled ({one_in(a['scheduled'], a['cancelled'])})."
    if s7:
        q2 += f" In the last {len(fd)} full days, {c7:,} of {s7:,} were cancelled ({one_in(s7, c7)})."
    out = [(f"Is the {rid} bus cancelled today?", q1), (f"How often is the {rid} bus cancelled?", q2)]
    if d30.get("observed"):
        out.append((f"Is the {rid} bus usually on time?",
                    f"Over the last 30 days, {d30['ontime_pct']}% of route {rid} trips with live tracking left their first stop on time, "
                    "meaning no more than 5 minutes 59 seconds late (the Transport for NSW definition)."))
    out.append(("Where do these figures come from?",
                "They're worked out by Northern Beaches Bus Watch from Keolis's own live data, published by Transport for NSW, "
                "checked about every 5 minutes. School services and charters aren't counted. Bus Watch is independent and not "
                "linked to Keolis Downer or Transport for NSW."))
    return out


SHARE_MARK = os.path.join(ROOT, "data", "social", "share_day.txt")


def share_day():
    try:
        return open(SHARE_MARK).read().strip()
    except OSError:
        return ""


def share_url(rid):
    """Facebook keeps a picture by its address, so the address changes with each day's picture."""
    d = share_day()
    if d and os.path.exists(os.path.join(OUT, slug(rid), "share.png")):
        return f"{SITE}/route/{slug(rid)}/share.png?d={d}"
    return None


def share_images(routes, now, today, force=False):
    """One preview picture per route (25 Dec 2026), shown when a route page is shared on Facebook,
    Messenger and the like. Whole days only, made once a day after 4am when the day before is locked."""
    if not force and (share_day() == today or now.hour < 4):
        return
    from PIL import Image, ImageDraw, ImageFont
    fdir = os.path.join(ROOT, "fonts")
    def F(n, w):
        return ImageFont.truetype(os.path.join(fdir, f"Inter-{w}.otf"), n)
    NAVY, GREY, BLUE = "#0f2747", "#4a5a6e", "#1a5fb4"
    first = None
    made = 0
    for rid, r in routes.items():
        if not re.match(r"^[A-Z]*\d", rid):
            continue
        fd = finished_days(r, today)
        if not fd:
            continue
        first = first or fd[0][0]
        last = fd[-1][0]
        s_all, c_all = sum(x[1] for x in fd), sum(x[2] for x in fd)
        w7 = fd[-7:]
        s7, c7 = sum(x[1] for x in w7), sum(x[2] for x in w7)
        w30 = [x for x in fd if (datetime.fromisoformat(last) - datetime.fromisoformat(x[0])).days < 30 and len(x) >= 5]
        obs, late = sum(x[3] for x in w30), sum(x[4] for x in w30)
        im = Image.new("RGB", (1200, 630), "#ffffff")
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, 1200, 92], fill=NAVY)
        dr.text((60, 46), "Northern Beaches Bus Watch", font=F(38, "Bold"), fill="#ffffff", anchor="lm")
        dr.text((60, 160), f"Route {rid}", font=F(92, "Black"), fill=NAVY, anchor="lm")
        dr.text((60, 238), "Cancellations and delays", font=F(40, "SemiBold"), fill=GREY, anchor="lm")
        y = 318
        lines = [(f"Last {len(w7)} days:", f"{c7:,} of {s7:,} trips cancelled ({one_in(s7, c7)})"),
                 (f"Since {nice_date(fd[0][0])[:-5]}:", f"{c_all:,} of {s_all:,} cancelled ({one_in(s_all, c_all)})")]
        if obs:
            lines.append(("On time:", f"{round(100 * (obs - late) / obs, 1)}% left on time, last 30 days"))
        for k, v in lines:
            dr.text((60, y), k, font=F(36, "Bold"), fill=BLUE, anchor="lm")
            kw = dr.textlength(k, font=F(36, "Bold"))
            dr.text((60 + kw + 14, y), v, font=F(36, "Medium"), fill=NAVY, anchor="lm")
            y += 66
        dr.line([60, 548, 1140, 548], fill="#e2e2e2", width=2)
        dr.text((60, 586), f"Figures to {nice_date(last)} · From Transport for NSW open data", font=F(26, "Regular"), fill=GREY, anchor="lm")
        dr.text((1140, 586), "nbbuswatch.github.io", font=F(26, "Bold"), fill=NAVY, anchor="rm")
        p = os.path.join(OUT, slug(rid))
        os.makedirs(p, exist_ok=True)
        im.quantize(colors=64).save(os.path.join(p, "share.png"), optimize=True)
        made += 1
    os.makedirs(os.path.dirname(SHARE_MARK), exist_ok=True)
    with open(SHARE_MARK, "w") as f:
        f.write(today + "\n")
    print(f"share images: {made}")


HWC_CSS = "h2{margin-top:22px}li{margin:6px 0}"


def how_we_count(since):
    """A page of its own on how every figure is worked out (25 Dec 2026), built from the home page's
    'How this is measured' section so the two never drift apart. Only written when the words change."""
    src = open(os.path.join(ROOT, "index.html")).read()
    m = re.search(r"<summary>How this is measured</summary>(.*?)</details>", src, re.S)
    if not m:
        print("how-we-count: section not found")
        return
    body = m.group(1).replace('<span id="mStart"></span>', since)
    url = f"{SITE}/how-we-count/"
    title = "How Northern Beaches bus cancellations are counted | Bus Watch"
    desc = ("How Northern Beaches Bus Watch works out cancelled and late Keolis buses from Transport for NSW open data: "
            "what counts as cancelled, on time and late, what's left out, and every change to the method.")
    ld = json.dumps({"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "name": title, "description": desc, "url": url},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Northern Beaches Bus Watch", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "How we count", "item": url}]}]})
    page = head(title, desc, url).replace("</style>", HWC_CSS + "</style>", 1) + f"""
<p class="sub"><a href="/">Northern Beaches Bus Watch</a> › How we count</p>
<h1>How the figures are counted</h1>
<p class="sub">Every figure on Bus Watch is worked out from Keolis's own live data, published by Transport for NSW, checked about every 5 minutes. This page explains what each one means.</p>
{body}
<p class="sub"><a href="/route/">Cancellations by route</a> · <a href="/">Live times and today's figures</a></p>
<p class="sub" style="font-size:11px">© 2026 <a href="/">Northern Beaches Bus Watch</a> · <a href="/vision/">Our vision</a></p>
</main><script type="application/ld+json">{ld}</script>{GC}</body></html>"""
    p = os.path.join(ROOT, "how-we-count")
    os.makedirs(p, exist_ok=True)
    f = os.path.join(p, "index.html")
    try:
        if open(f).read() == page:
            return
    except OSError:
        pass
    with open(f, "w") as fh:
        fh.write(page)


def home_seo_line(summ, now):
    """Bake today's headline into the home page's FAQ (24 Dec 2026), so search engines and AI tools that
    don't run scripts still see real figures. Written at most once an hour to keep commits small;
    the page refreshes the same line live for visitors."""
    live = load("data/live.json")
    sched, cxl = live.get("scheduled") or 0, live.get("count") or 0
    if not sched:
        return
    t7 = (summ.get("totals") or {}).get("7") or {}
    hour = now.strftime("%-I%p").lower() + " " + now.strftime("%-d %b %Y")
    txt = (f"At {hour}, {cxl:,} of {sched:,} Keolis trips due so far that day had been cancelled ({100 * cxl / sched:.1f}%)"
           + (f". Over the last 7 days, {t7['cancelled']:,} of {t7['scheduled']:,} trips were cancelled ({100 * t7['cancelled'] / t7['scheduled']:.1f}%)"
              if t7.get("scheduled") else "") + ". Updated about every 5 minutes.")
    fp = os.path.join(ROOT, "index.html")
    with open(fp) as f:
        page = f.read()
    m = re.search(r"<!--SEO-LINE-->(.*?)<!--/SEO-LINE-->", page, re.S)
    if not m or f"At {hour}," in m.group(1):
        return
    page = page[:m.start(1)] + html.escape(txt, quote=False) + page[m.end(1):]
    with open(fp, "w") as f:
        f.write(page)
    print("home figure line updated")


INDEXNOW_KEY = "10c246a82f97f3498e34c14724a3873c"


def indexnow(urls):
    """Tell Bing, DuckDuckGo, Yandex etc. about the pages, once a day (IndexNow; free, no account)."""
    mark = os.path.join(ROOT, "data", "social", "indexnow_last.txt")
    today = date.today().isoformat()
    try:
        if open(mark).read().strip() == today:
            return
    except OSError:
        pass
    try:
        import requests
        r = requests.post("https://api.indexnow.org/indexnow", timeout=20, json={
            "host": "nbbuswatch.github.io", "key": INDEXNOW_KEY,
            "keyLocation": f"{SITE}/{INDEXNOW_KEY}.txt", "urlList": urls})
        print("indexnow:", r.status_code)
        if r.status_code in (200, 202):
            with open(mark, "w") as f:
                f.write(today)
    except Exception as e:
        print("indexnow failed:", e)


if __name__ == "__main__":
    main()
