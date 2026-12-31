"""Build the reports archive page. Usage: archive_page.py FOLDER
FOLDER holds one sub-folder per month (YYYY-MM) with route-summary-report.pdf, route-*-detailed.pdf and month.json.
Writes FOLDER/index.html. Only run by archive_publish (tools/study/archive.sh) when the archive switch is on."""
import datetime as dt, html, json, os, re, sys

root = sys.argv[1]
months = sorted((m for m in os.listdir(root) if re.fullmatch(r"\d{4}-\d{2}", m)), reverse=True)


def route_key(r):
    n = re.match(r"\d+", r)
    return (int(n.group()) if n else 9999, r)


def day(d):
    return dt.date.fromisoformat(d).strftime("%-d %B %Y")


blocks = []
for m in months:
    d = os.path.join(root, m)
    info = {}
    if os.path.exists(os.path.join(d, "month.json")):
        info = json.load(open(os.path.join(d, "month.json")))
    name = dt.date.fromisoformat(m + "-01").strftime("%B %Y")
    span = f"{day(info['start'])} to {day(info['end'])}" if info.get("start") and info.get("end") else name
    routes = sorted((re.match(r"route-(.+)-detailed\.pdf$", f).group(1) for f in os.listdir(d) if re.match(r"route-.+-detailed\.pdf$", f)), key=route_key)
    chips = "".join(f'<a href="{m}/route-{html.escape(r)}-detailed.pdf">{html.escape(r)}</a>' for r in routes)
    summ = f'<a class="btn" href="{m}/route-summary-report.pdf">Summary: all routes ranked, {html.escape(name)} (PDF)</a>' if os.path.exists(os.path.join(d, "route-summary-report.pdf")) else ""
    blocks.append(f'<h2 id="m{m}">{html.escape(name)}</h2><p class="sub">Covers {html.escape(span)}. {len(routes)} routes. Tap a route number for its full report (PDF).</p>{summ}<div class="chips">{chips}</div>')

body = "".join(blocks) or '<p class="sub">No monthly reports yet.</p>'
jump = " · ".join(f'<a href="#m{m}">{dt.date.fromisoformat(m + "-01").strftime("%b %Y")}</a>' for m in months)
page = f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Monthly run-time reports | Northern Beaches Bus Watch</title>
<meta name="description" content="Monthly reports on how much time the timetable gives each Northern Beaches bus route, compared with real trips.">
<link rel="icon" href="/icons/icon-192.png">
<style>:root{{color-scheme:light dark;--bg:#f6f6f4;--card:#fff;--t:#191919;--t2:#666;--b:#e2e2e2;--a:#1a5fb4}}
@media (prefers-color-scheme:dark){{:root{{--bg:#111;--card:#191919;--t:#efefef;--t2:#9c9c9c;--b:#2e2e2e;--a:#78aeed}}}}
@font-face{{font-family:Inter;src:url(/fonts/inter-var-latin.woff2) format("woff2");font-weight:100 900;font-display:swap}}
body{{margin:0;background:var(--bg);color:var(--t);font:15px/1.45 Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
main{{max-width:900px;margin:0 auto;padding:16px}}a{{color:inherit;text-decoration:underline;text-decoration-style:dotted;text-underline-offset:3px}}
h1{{font-size:24px;line-height:1.2;margin:8px 0}}h2{{font-size:20px;margin:24px 0 6px}}.sub{{color:var(--t2);font-size:14px}}
.site{{display:flex;align-items:center;gap:10px;font-size:21px;font-weight:700;text-decoration:none}}.site img{{width:36px;height:36px;border-radius:50%}}
.btn{{display:block;text-align:center;background:var(--t);color:var(--card);text-decoration:none;font-weight:700;padding:12px;border-radius:99px;margin:12px 0}}
.chips a{{display:inline-block;margin:4px;padding:6px 12px;border:1px solid var(--b);border-radius:20px;background:var(--card);text-decoration:none;font-weight:600}}.chips a:hover{{border-color:var(--a);color:var(--a)}}
.note{{background:var(--card);border:1px solid var(--b);border-left:4px solid #e5a50a;border-radius:10px;padding:10px 12px;font-size:14px;margin:16px 0}}</style></head><body><main>
<a class="site" href="/"><img src="/icons/icon-192.png" alt="">Northern Beaches Bus Watch</a>
<p class="sub"><a href="/">Home</a> › Monthly run-time reports</p>
<h1>Monthly run-time reports</h1>
<p>Each month we compare the time the timetable gives every Northern Beaches route with how long real trips took in traffic. There's one summary with every route ranked, and a full report for each route.</p>
<p class="sub">{jump}</p>
{body}
<div class="note">These reports are independent estimates worked out from Transport for NSW open data (CC BY 4.0) and OpenStreetMap (ODbL), and they may contain errors. Results are grouped by route, day and time of day. No bus, driver or single trip is shown. Northern Beaches Bus Watch is not affiliated with or endorsed by Keolis Downer or Transport for NSW.</div>
<p class="sub"><a href="/">Back to Bus Watch</a> · <a href="mailto:nbbuswatch@gmail.com?subject=Bus%20Watch%20reports">Contact: nbbuswatch@gmail.com</a></p>
</main></body></html>
"""
open(os.path.join(root, "index.html"), "w").write(page)
print("page built:", len(months), "months")
