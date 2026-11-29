"""Build one static page per route (route/<id>/), a route index (route/), sitemap.xml and robots.txt.

Plain HTML with the figures baked in, so Google can read them and people searching
"B1 bus cancelled" land on the right page. Figures refresh live from data/routes.json in the browser.
Run: python tools/build_route_pages.py   (the collect workflow runs it every cycle)
"""
import html
import json, os, re
from urllib.parse import quote
from datetime import date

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


CSS = """:root{color-scheme:light dark;--bg:#f6f6f4;--card:#fff;--t:#191919;--t2:#666;--b:#e2e2e2;--a:#1a5fb4}
@media (prefers-color-scheme:dark){:root{--bg:#111;--card:#191919;--t:#efefef;--t2:#9c9c9c;--b:#2e2e2e;--a:#78aeed}}
body{margin:0;background:var(--bg);color:var(--t);font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:720px;margin:0 auto;padding:16px}a{color:var(--a)}h1{font-size:26px;line-height:1.2;margin:8px 0}
.sub{color:var(--t2);font-size:14px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:16px 0}
.box{background:var(--card);border:1px solid var(--b);border-radius:12px;padding:12px;text-align:center}
.big{font-size:26px;font-weight:800}.lbl{font-size:13px;color:var(--t2)}
table{width:100%;border-collapse:collapse;background:var(--card);border-radius:12px;overflow:hidden;font-size:15px}
td,th{padding:8px 10px;border-bottom:1px solid var(--b);text-align:left}th{font-size:13px;color:var(--t2)}
.btn{display:block;text-align:center;background:var(--a);color:#fff;text-decoration:none;font-weight:700;padding:12px;border-radius:12px;margin:16px 0}
.chips a{display:inline-block;margin:4px;padding:6px 12px;border:1px solid var(--b);border-radius:20px;background:var(--card);text-decoration:none}
.homebar{display:flex;align-items:center;gap:10px;margin:0 0 8px}.homebtn{display:inline-flex;align-items:center;gap:6px;min-height:44px;padding:0 16px;border-radius:99px;background:var(--a);color:#fff!important;font-weight:700;text-decoration:none;font-size:15px}"""

GC = ('<script data-goatcounter="https://nbbuswatch.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>')


def head(title, desc, url):
    t, d = html.escape(title), html.escape(desc)
    return f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{t}</title><meta name="description" content="{d}"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Northern Beaches Bus Watch">
<meta property="og:title" content="{t}"><meta property="og:description" content="{d}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/icons/facebook-cover.png"><link rel="icon" href="/icons/icon-192.png">
<style>{CSS}</style></head><body><main>"""


def route_page(rid, r, since, updated):
    a, d30 = r["all"], r.get("d30", r["all"])
    url = f"{SITE}/route/{slug(rid)}/"
    title = f"Route {rid} bus cancellations & delays today | Northern Beaches Bus Watch"
    desc = (f"Is the {rid} bus cancelled? {a['cancelled']} of {a['scheduled']} Keolis route {rid} trips "
            f"cancelled ({a['cancel_pct']}%) since {since}. Live, independent tracking from Transport for NSW data.")
    days = "".join(
        f"<tr><td>{nice_date(dd)}{' (so far)' if dd == updated[:10] else ''}</td><td>{s}</td><td>{c}</td><td>{round(100*c/s,1) if s else 0}%</td></tr>"
        for dd, s, c, *_ in reversed(r.get("daily", [])[-14:]))
    recent = "".join(
        f"<tr><td>{nice_date(dd, int(t.split(':')[0]) // 24)}</td><td>{nice_time(t)}</td><td>{html.escape(to)}</td></tr>"
        for dd, t, to in r.get("recent", [])[:10]) or '<tr><td colspan="3">No cancellations recorded yet.</td></tr>'
    ontime = f"{d30['ontime_pct']}%" if d30.get("observed") else "n/a"
    ld = json.dumps({"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc, "url": url,
                     "dateModified": updated})
    return head(title, desc, url) + f"""
<div class="homebar"><a class="homebtn" href="/">🏠 Home</a></div>
<p class="sub"><a href="/">Northern Beaches Bus Watch</a> › <a href="/route/">Routes</a> › {html.escape(rid)}</p>
<h1>Route {html.escape(rid)} cancellations and delays</h1>
<p class="sub">Keolis Downer Northern Beaches (Region 8). Tracked since {since}. School services and charters excluded.</p>
<div class="grid" id="stats" data-route="{html.escape(rid)}">
<div class="box"><div class="big" id="cx">{a['cancelled']}</div><div class="lbl">trips cancelled</div></div>
<div class="box"><div class="big" id="cp">{a['cancel_pct']}%</div><div class="lbl">of {a['scheduled']} scheduled</div></div>
<div class="box"><div class="big" id="ot">{ontime}</div><div class="lbl">left on time*</div></div></div>
<a class="btn" href="/#route={quote(rid)}">Is the {html.escape(rid)} running now? Live times →</a>
<h2>Latest cancelled {html.escape(rid)} trips</h2>
<table><tr><th>Date</th><th>Due to leave</th><th>Towards</th></tr>{recent}</table>
<h2>Day by day</h2>
<table><tr><th>Date</th><th>Scheduled</th><th>Cancelled</th><th>Rate</th></tr>{days}</table>
<p class="sub">*On time = left its first stop less than 5 minutes late, out of trips with live tracking.
Figures are calculated from Transport for NSW open data (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>), checked about every 5 minutes. Independent, not affiliated
with Keolis Downer or Transport for NSW. Page updated {updated[:16].replace('T', ' ')}.</p>
</main><script type="application/ld+json">{ld}</script>
<script>fetch("/data/routes.json",{{cache:"no-store"}}).then(r=>r.json()).then(d=>{{const r=d[{json.dumps(rid)}];if(!r)return;
const a=r.all,b=r.d30||a;document.getElementById("cx").textContent=a.cancelled;document.getElementById("cp").textContent=a.cancel_pct+"%";
if(b.observed)document.getElementById("ot").textContent=b.ontime_pct+"%";}}).catch(()=>{{}});</script>{GC}</body></html>"""


def main():
    routes = load("data/routes.json")
    summ = load("data/summary.json")
    since = nice_date(summ.get("first_date", "2026-11-26"))
    updated = summ.get("updated", "")
    ids = sorted((k for k in routes if re.match(r"^[A-Z]*\d", k)), key=sort_key)
    urls = [f"{SITE}/", f"{SITE}/route/"]
    for rid in ids:
        p = os.path.join(OUT, slug(rid))
        os.makedirs(p, exist_ok=True)
        page = route_page(rid, routes[rid], since, updated)
        with open(os.path.join(p, "index.html"), "w") as f:
            f.write(page)
        urls.append(f"{SITE}/route/{slug(rid)}/")
    worst = sorted(ids, key=lambda k: -routes[k]["all"]["cancel_pct"])
    chips = "".join(f'<a href="/route/{slug(k)}/">{html.escape(k)}</a>' for k in ids)
    rows = "".join(f'<tr><td><a href="/route/{slug(k)}/">{html.escape(k)}</a></td><td>{routes[k]["all"]["cancelled"]}</td>'
                   f'<td>{routes[k]["all"]["cancel_pct"]}%</td></tr>' for k in worst if routes[k]["all"]["scheduled"] >= 20)
    idx = head("Northern Beaches bus routes: cancellations by route | Bus Watch",
               f"Cancellations and delays for every Keolis Northern Beaches bus route (B1, 199, 100 and more), tracked since {since}.",
               f"{SITE}/route/") + f"""
<div class="homebar"><a class="homebtn" href="/">🏠 Home</a></div>
<p class="sub"><a href="/">Northern Beaches Bus Watch</a> › Routes</p><h1>Cancellations by route</h1>
<p class="sub">Keolis Downer Northern Beaches (Region 8), tracked since {since}. School services and charters excluded.</p>
<div class="chips">{chips}</div><h2>Most cancelled routes</h2>
<table><tr><th>Route</th><th>Cancelled</th><th>Rate</th></tr>{rows}</table>
<p class="sub">Routes with at least 20 scheduled trips. Figures calculated from Transport for NSW open data (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>). Independent; not affiliated with Keolis Downer or Transport for NSW.</p></main>{GC}</body></html>"""
    with open(os.path.join(OUT, "index.html"), "w") as f:
        f.write(idx)
    lastmod = updated[:10] or date.today().isoformat()
    with open(os.path.join(ROOT, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "".join(f"<url><loc>{u}</loc><lastmod>{lastmod}</lastmod><changefreq>daily</changefreq></url>\n" for u in urls)
                + "</urlset>\n")
    with open(os.path.join(ROOT, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    print(f"built {len(ids)} route pages")
    indexnow(urls)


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
