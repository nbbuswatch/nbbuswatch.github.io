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
s, b = get("https://opendata.transport.nsw.gov.au/data/dataset/43fb02b2-fc26-48ac-b8ef-53ac3afa5048/resource/aa67489d-0765-4452-a032-336457b0a937/download/historicaldata.yaml", hdr={"User-Agent": "nbbuswatch-incidents"})
print("SPEC", s, len(b)); print(b.decode("utf-8", "replace")[:9000])
for name in ["incident-open", "incident-closed", "incident", "regional/lga-incidents-closed"]:
    s, b = get(f"https://api.transport.nsw.gov.au/v1/live/hazards/{name}.json")
    try:
        f = json.loads(b).get("features", [])
        cr = sorted(x["properties"].get("created", 0) for x in f)
        print(name, s, len(f), time.strftime("%Y-%m-%d %H:%M", time.gmtime(cr[0] / 1000)) if cr else "-",
              time.strftime("%Y-%m-%d %H:%M", time.gmtime(cr[-1] / 1000)) if cr else "-",
              sorted({k for x in f[:50] for k in x["properties"]}))
    except Exception as e:
        print(name, s, "unparsed", b[:200])
