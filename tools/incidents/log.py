"""Private log of traffic incidents on Region 8 bus roads that involve or mention buses (owner asked 24 Dec 2026).

Sources (TfNSW open data, same TFNSW_API_KEY as the rest of the site):
  - Live Traffic hazards: incident/open, incident/closed, regional-lga-incident/open and /closed (polled every 20 min)
  - Historical Traffic API (/v1/traffic/historicaldata): rolling 3 months, used for the backfill from 28 Nov 2026
    and a daily catch-up of the last 3 days

Kept: incidents within NEAR_M metres of a Region 8 bus stop north of the Harbour (data/stops.json), sorted into
  bus       - the incident itself names a bus (e.g. "CRASH Car and bus", "BREAKDOWN Bus")
  affected  - only the advice text mentions buses (diversions, delays to buses)
  context   - any other crash or breakdown on a bus route road
Nothing here names a bus, driver or run: TfNSW's text doesn't, and none is added.

The log is NOT published. Month files live encrypted on the incident-log branch (key made from TFNSW_API_KEY, like
the mail outbox). `export` hands a copy over encrypted to a public key given at run time.

  python tools/incidents/log.py live [--days 3]  poll the live feeds (+ history for the last N days)
  python tools/incidents/log.py backfill FROM    history from FROM (YYYY-MM-DD) to now, in 7-day chunks
  python tools/incidents/log.py export           needs PUBKEY (base64 PEM); writes $RUNNER_TEMP/out/*
"""
import base64
import datetime as dt
import glob
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

SYD = ZoneInfo("Australia/Sydney")
BRANCH = "incident-log"
NEAR_M = 300
API = "https://api.transport.nsw.gov.au/v1"
LIVE = ["incident/open", "incident/closed", "regional-lga-incident/open", "regional-lga-incident/closed"]
CENTRE = (-33.74, 151.25)    # history search circle: covers North Sydney to Palm Beach and Chatswood
RADIUS_KM = 25
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
KEY = os.environ.get("TFNSW_API_KEY", "").strip()

BUS = re.compile(r"\bbus(es)?\b(?!\s*(lanes?|stops?|zones?|ways?|interchange|bays?|shelters?|only|priority))", re.I)
BUS_ANY = re.compile(r"\bbus(es)?\b", re.I)
CRASH = re.compile(r"\bcra[s]?h|accident|collision|vehicle fire|car fire|rollover", re.I)   # car breakdowns are left out
START = "2026-11-28 00:00"   # Bus Watch data starts here; older records the history API returns are dropped


def get(url, body=None):
    hdr = {"Authorization": f"apikey {KEY}", "Accept": "application/json", "User-Agent": "nbbuswatch-incidents"}
    if body is not None:
        hdr["Content-Type"] = "application/json"
        body = json.dumps(body).encode()
    err = None
    for t in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=hdr), timeout=120) as r:
                return json.loads(r.read())
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ConnectionError) as e:
            err = e
            time.sleep(5 * (t + 1))
    raise RuntimeError(f"{url.split('/v1/')[-1]}: {str(err)[:120]}")


# ---------- area ----------
def load_stops():
    d = json.load(open(os.path.join(ROOT, "data", "stops.json")))
    return [(s[1], s[2]) for s in d["stops"] if s[1] > -33.850]   # north of the Harbour only


def metres(a, b):
    la = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 111320, (a[1] - b[1]) * 111320 * math.cos(la))


def points(geom):
    out = []

    def walk(x):
        if isinstance(x, list) and len(x) >= 2 and all(isinstance(v, (int, float)) for v in x[:2]):
            out.append((x[1], x[0]))
        elif isinstance(x, list):
            for y in x:
                walk(y)
    walk((geom or {}).get("coordinates"))
    return out


class Area:
    def __init__(self):
        self.grid = {}
        for p in load_stops():
            self.grid.setdefault((round(p[0] * 200), round(p[1] * 200)), []).append(p)

    def nearest(self, pts):
        best = None
        for p in pts:
            gx, gy = round(p[0] * 200), round(p[1] * 200)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for s in self.grid.get((gx + dx, gy + dy), []):
                        m = metres(p, s)
                        if best is None or m < best:
                            best = m
        return best


# ---------- one hazard -> record ----------
def strip(s):
    if isinstance(s, (list, dict)):
        s = json.dumps(s)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(s or ""))).strip()


def syd(ms):
    try:
        return dt.datetime.fromtimestamp(int(ms) / 1000, SYD).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return ""


def record(feat, area, source, layer):
    p = as_obj(feat.get("properties")) or {}
    if not isinstance(p, dict):
        return None
    created = p.get("created")
    if not created:
        return None
    if syd(created) < START:
        return None
    pts = points(as_obj(feat.get("geometry")))
    near = area.nearest(pts) if pts else None
    if near is None or near > NEAR_M:
        return None
    name = " ".join(strip(p.get(k)) for k in ("displayName", "headline", "mainCategory", "subCategoryA", "subCategoryB"))
    advice = " ".join(strip(p.get(k)) for k in ("otherAdvice", "adviceA", "adviceB", "adviceC", "publicTransport",
                                                "diversions", "additionalInfo"))
    if BUS.search(name):
        kind = "bus"
    elif BUS_ANY.search(advice) or BUS_ANY.search(name):
        kind = "affected"
    elif CRASH.search(name):
        kind = "context"
    else:
        return None
    roads = p.get("roads") or [{}]
    r0 = roads[0] if roads and isinstance(roads[0], dict) else {}
    ended = bool(p.get("ended"))
    return {
        "key": f"{feat.get('id')}-{created}", "id": feat.get("id"), "layer": layer, "kind": kind,
        "created": syd(created), "month": syd(created)[:7], "updated": syd(p.get("lastUpdated")),
        "ended": ended, "ended_at": syd(p.get("lastUpdated")) if ended else "",
        "suburb": (r0.get("suburb") or "").title(), "street": r0.get("mainStreet") or "",
        "cross": r0.get("crossStreet") or "", "qualifier": r0.get("locationQualifier") or "",
        "category": strip(p.get("displayName")) or strip(p.get("mainCategory")),
        "sub": " / ".join(x for x in (strip(p.get("subCategoryA")), strip(p.get("subCategoryB"))) if x),
        "headline": strip(p.get("headline"))[:200], "advice": advice[:400],
        "attending": p.get("attendingGroups") or [], "major": bool(p.get("isMajor")),
        "impacting": bool(p.get("impactingNetwork")), "delay_min": p.get("expectedDelay"),
        "lat": round(pts[0][0], 5), "lon": round(pts[0][1], 5), "metres_from_stop": round(near),
        "source": source,
    }


# ---------- encrypted store ----------
def skey():
    return hashlib.sha256(f"nbw-incidents-v1:{KEY}".encode()).hexdigest()


def crypt(data, decrypt=False):
    env = dict(os.environ, INC_SK=skey())
    cmd = ["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-pass", "env:INC_SK"]
    cmd += ["-d"] if decrypt else ["-salt"]
    return subprocess.run(cmd, input=data, capture_output=True, env=env, check=True).stdout


def repo_url():
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY") or "nbbuswatch/nbbuswatch.github.io"
    return f"https://x-access-token:{tok}@github.com/{repo}.git"


def git(d, *a, check=True):
    return subprocess.run(["git", "-C", d, *a], capture_output=True, text=True, check=check)


def store_open():
    d = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "incident-store")
    shutil.rmtree(d, ignore_errors=True)
    r = subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", BRANCH, "--single-branch", repo_url(), d],
                       capture_output=True, text=True)
    if r.returncode != 0:
        os.makedirs(d, exist_ok=True)
        git(d, "init", "-q", "-b", BRANCH)
        git(d, "remote", "add", "origin", repo_url())
        with open(os.path.join(d, "README.txt"), "w") as fh:
            fh.write("Private Bus Watch incident log (encrypted, one file per month). Not published. "
                     "See tools/incidents/log.py on main.\n")
    git(d, "config", "user.name", "Northern Beaches Bus Watch")
    git(d, "config", "user.email", "nbbuswatch@users.noreply.github.com")
    return d


def load_month(d, month):
    f = os.path.join(d, f"{month}.json.enc")
    return json.loads(crypt(open(f, "rb").read(), True)) if os.path.exists(f) else {}


RANK = {"context": 0, "affected": 1, "bus": 2}


def merge(recs):
    """Add or refresh records in the encrypted month files. Returns (new, updated)."""
    d = store_open()
    by_month, new, upd = {}, 0, 0
    for r in recs:
        by_month.setdefault(r["month"], {})[r["key"]] = r   # one per key per run (last wins)
    stamp = dt.datetime.now(SYD).strftime("%Y-%m-%d %H:%M")
    for f in glob.glob(os.path.join(d, "*.json.enc")):   # tidy: drop anything outside the log's scope
        month = os.path.basename(f)[:7]
        cur = load_month(d, month)
        keep = {k: v for k, v in cur.items() if v.get("created", "") >= START and (v.get("kind") != "context" or CRASH.search(v.get("category", "") + " " + v.get("sub", "")))}
        if not keep:
            os.remove(f)
        elif len(keep) != len(cur):
            with open(f, "wb") as fh:
                fh.write(crypt(json.dumps(keep, sort_keys=True).encode()))
    for month, rs in by_month.items():
        cur = load_month(d, month)
        changed = False
        for key, r in rs.items():
            old = cur.get(key)
            if old is None:
                cur[key] = dict(r, first_seen=stamp)
                new += 1
                changed = True
                continue
            nr = dict(r, first_seen=old.get("first_seen", stamp))
            if old.get("source") != r["source"]:
                nr["source"] = "live+history"
            if RANK.get(old.get("kind"), 0) > RANK.get(r["kind"], 0):
                nr["kind"] = old["kind"]   # never downgrade: later updates can drop the bus wording
            if (r.get("updated") or "") >= (old.get("updated") or "") and nr != old:
                cur[key] = nr
                upd += 1
                changed = True
        if changed:
            with open(os.path.join(d, f"{month}.json.enc"), "wb") as fh:
                fh.write(crypt(json.dumps(cur, sort_keys=True).encode()))
    git(d, "add", "-A")
    if git(d, "commit", "-q", "-m", "incident log update", check=False).returncode == 0:
        for t in range(6):
            if git(d, "push", "-q", "origin", f"HEAD:{BRANCH}", check=False).returncode == 0:
                break
            time.sleep(7 * (t + 1))
            git(d, "pull", "-q", "--rebase", "origin", BRANCH, check=False)
        else:
            raise RuntimeError("could not push the incident log")
    return new, upd


# ---------- sources ----------
def from_live(area):
    out = []
    for path in LIVE:
        try:
            j = get(f"{API}/live/hazards/{path}")
        except Exception as e:
            print(f"::warning::{e}")
            continue
        for f in j.get("features", []):
            r = record(f, area, "live", path.split("/")[0])
            if r:
                out.append(r)
    return out


def from_history(area, start, end):
    out, layers, shapes = [], {}, {}
    t = start
    while t < end:
        t2 = min(t + dt.timedelta(days=7), end)
        body = {"created": t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "end": t2.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "latitude": CENTRE[0], "longitude": CENTRE[1], "radius": RADIUS_KM, "showHistory": False}
        j = get(f"{API}/traffic/historicaldata", body)
        for item in j.get("result") or []:
            hz = as_obj((as_obj(item) or {}).get("Hazards")) or {}
            layer = str(hz.get("layerName") or "?")
            layers[layer] = layers.get(layer, 0) + 1
            if not ("incident" in layer.lower() or layer.lower().startswith("lga")):
                continue
            feats = as_obj(hz.get("features")) or []
            if isinstance(feats, dict):
                feats = [feats]
            for f in feats:
                f = as_obj(f)
                if not isinstance(f, dict):
                    shapes[type(f).__name__] = shapes.get(type(f).__name__, 0) + 1
                    continue
                r = record(f, area, "history", layer)
                if r:
                    out.append(r)
        t = t2
    print("history layers read:", ", ".join(f"{k} {v}" for k, v in sorted(layers.items())),
          "| skipped shapes:", shapes or "none")
    return out


def as_obj(x):
    """The history API sometimes nests JSON as text."""
    if isinstance(x, (str, bytes)):
        try:
            return json.loads(x)
        except Exception:
            return x
    return x


def counts(recs):
    c = {}
    for r in recs:
        c[r["kind"]] = c.get(r["kind"], 0) + 1
    return ", ".join(f"{k} {v}" for k, v in sorted(c.items())) or "none"


# ---------- export (encrypted to a one-off public key) ----------
def export():
    d = store_open()
    out = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "out")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    allr = []
    for f in sorted(glob.glob(os.path.join(d, "*.json.enc"))):
        allr += list(json.loads(crypt(open(f, "rb").read(), True)).values())
    plain = json.dumps(sorted(allr, key=lambda r: r["created"]), indent=1).encode()
    kf, pf = os.path.join(out, "k.bin"), os.path.join(out, "pub.pem")
    with open(kf, "wb") as fh:
        fh.write(os.urandom(32))
    with open(pf, "wb") as fh:
        fh.write(base64.b64decode(os.environ["PUBKEY"]))
    subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-out", os.path.join(out, "log.enc"),
                    "-pass", f"file:{kf}"], input=plain, check=True)
    subprocess.run(["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", pf, "-pkeyopt", "rsa_padding_mode:oaep",
                    "-in", kf, "-out", os.path.join(out, "k.enc")], check=True)
    os.remove(kf)
    os.remove(pf)
    print("exported", len(allr), "records")


def main():
    if not KEY:
        sys.exit("TFNSW_API_KEY missing")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "live"
    if cmd == "export":
        return export()
    area = Area()
    now = dt.datetime.now(SYD)
    recs = []
    if cmd == "live":
        recs = from_live(area)
        if len(sys.argv) > 3 and sys.argv[2] == "--days" and int(sys.argv[3]) > 0:
            try:
                recs += from_history(area, now - dt.timedelta(days=int(sys.argv[3])), now)
            except Exception as e:
                print(f"::warning::history catch-up failed: {e}")
    elif cmd == "backfill":
        start = dt.datetime.fromisoformat(sys.argv[2]).replace(tzinfo=SYD)
        recs = from_history(area, start, now) + from_live(area)
    else:
        sys.exit(f"unknown command {cmd}")
    new, upd = merge(recs)
    print(f"{cmd}: {new} new, {upd} updated in the log")   # no breakdown: Actions logs are public


if __name__ == "__main__":
    main()
