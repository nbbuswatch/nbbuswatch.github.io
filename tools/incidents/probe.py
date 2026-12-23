"""One-off check of the TfNSW traffic hazard sources (prints only counts, dates and the public API spec)."""
import json, os, sys, time, urllib.request
KEY = os.environ.get("TFNSW_API_KEY", "").strip()
H = {"Authorization": f"apikey {KEY}", "Accept": "application/json", "User-Agent": "nbbuswatch-incidents"}
def get(url, data=None, hdr=H):
    req = urllib.request.Request(url, data=data, headers=dict(hdr, **({"Content-Type": "application/json"} if data else {})))
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300]
    except Exception as e:
        return 0, str(e).encode()[:300]
def show(name, s, b):
    try:
        j = json.loads(b)
        f = j.get("features", j) if isinstance(j, dict) else j
        if isinstance(f, dict) and "result" in f:
            r = f["result"]; print(name, s, "count", f.get("count"), type(r).__name__, len(r) if hasattr(r, "__len__") else "")
            it = r[0] if isinstance(r, list) and r else r
            if isinstance(it, dict):
                print("  item keys:", sorted(it.keys()))
                for k, v in it.items():
                    if isinstance(v, dict): print("  sub", k, sorted(v.keys()))
                    elif isinstance(v, list) and v and isinstance(v[0], dict): print("  sublist", k, len(v), sorted(v[0].keys()))
            if isinstance(r, list):
                ds = sorted(str(x.get("created") or x.get("properties", {}).get("created") or "")[:16] for x in r if isinstance(x, dict))
                print("  created range", ds[:1], ds[-1:])
            return
        if isinstance(f, dict):
            print(name, s, "dict keys", list(f)[:20]); return
        props = [x.get("properties", x) for x in f]
        cr = sorted(p.get("created", 0) or 0 for p in props if isinstance(p, dict))
        fmt = lambda v: time.strftime("%Y-%m-%d %H:%M", time.gmtime(v / 1000)) if v else "-"
        print(name, s, len(f), fmt(cr[0]) if cr else "-", fmt(cr[-1]) if cr else "-")
        if f:
            print("  keys:", sorted(f[0].keys()), sorted(props[0].keys()) if isinstance(props[0], dict) else "")
    except Exception as e:
        print(name, s, "unparsed", type(e).__name__, b[:160])
for name in ["regional-lga-incident/closed"]:
    show(name, *get(f"https://api.transport.nsw.gov.au/v1/live/hazards/{name}"))
now = time.time()
for days, rad, hist in [(1, 2, False), (26, 25, False), (2, 2, True)]:
    body = {"created": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now - days * 86400)),
            "end": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now)),
            "latitude": -33.75, "longitude": 151.27, "radius": rad, "showHistory": hist}
    show(f"historical {days}d r{rad}", *get("https://api.transport.nsw.gov.au/v1/traffic/historicaldata", json.dumps(body).encode()))
