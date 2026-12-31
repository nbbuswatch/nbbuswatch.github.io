#!/usr/bin/env python3
"""Northern Beaches bus service tracker (Keolis Northern Beaches, Sydney Region 8).

Runs every ~10 minutes on GitHub Actions. Each run:
  1. Keeps timetables cached (Region 8 in full, other Sydney regions for comparison).
  2. Reads the live TfNSW bus trip-updates feed (all Sydney buses).
  3. Records cancelled trips and how late running trips are.
  4. Writes public data files in data/ for the dashboard and for download.

Working state (timetables, today's per-trip delays) lives in cache/, which the
workflow keeps between runs with actions/cache. It is not published.
"""
import csv
import datetime as dt
import gzip
import hashlib
import hmac
import io
import json
import math
import os
import re
import statistics
import sys
import zipfile
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo

import requests
from google.transit import gtfs_realtime_pb2

import planned

API = "https://api.transport.nsw.gov.au/v1/gtfs"
SYD = ZoneInfo("Australia/Sydney")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
HIST = os.path.join(DATA, "history")
CACHE = os.path.join(HERE, "cache")
STATIC_DIR = os.path.join(CACHE, "static")
STATE_DIR = os.path.join(CACHE, "state")

HOME_CODE = "GSBC008"                     # Keolis Northern Beaches
CROSS_CODE = "GSBC014"                    # CDC NSW (Forest district): only its routes through the Northern Beaches are tracked
DETAILED = {HOME_CODE, CROSS_CODE}
NB_VERSION = 3                            # bump to rebuild the detailed timetables (Northern Beaches route list)
# Rough outline of the Northern Beaches council area (lon, lat): Spit Bridge, coast to Palm Beach, Pittwater,
# then the western edge past Terrey Hills, Belrose, Davidson and Forestville back down Middle Harbour.
NB_POLY = [(151.244, -33.808), (151.262, -33.822), (151.30, -33.83), (151.36, -33.70), (151.35, -33.565), (151.27, -33.58),
           (151.20, -33.61), (151.19, -33.66), (151.205, -33.70), (151.195, -33.735), (151.195, -33.75), (151.205, -33.765),
           (151.215, -33.785), (151.235, -33.80)]
REGION_CODES = [f"GSBC{n:03d}" for n in range(1, 16)] + ["SBSC006"]
HOME_MAX_AGE_DAYS = 1
OTHER_MAX_AGE_DAYS = 7
MAX_REGION_DOWNLOADS_PER_RUN = 3
LATE_SECONDS = 359                        # "late" = more than 5 min 59 s behind (TfNSW bus contract KPI definition)
MAX_PLAUSIBLE_DELAY = 90 * 60             # readings beyond 90 min late are treated as feed glitches and ignored
EARLY_SECONDS = -59                       # TfNSW on-time window: no more than 59 s early, 5 min 59 s late
AM_PEAK = range(6, 9)                     # trips starting 06:00-08:59
PM_PEAK = range(16, 19)                   # trips starting 16:00-18:59
SCHEDULE_DAYS_BACK, SCHEDULE_DAYS_AHEAD = 2, 14
STATIC_VERSION = 5                        # bump to force timetables to reload
SCHOOL_ROUTE_TYPES = {"712"}              # GTFS extended type: school bus
SCHOOL_NAME = re.compile(r"^\d+n$")        # TfNSW school services are numbered like 560n


def is_school_route(route):
    """School services are excluded from all statistics."""
    return route.get("route_type", "") in SCHOOL_ROUTE_TYPES or bool(SCHOOL_NAME.match(route.get("route_short_name", "").strip()))

CXL_LOG = os.path.join(DATA, "cancellations.csv")
CDC_CXL_LOG = os.path.join(DATA, "cdc_cancellations.csv")
CDC_FILE = os.path.join(DATA, "cdc.json")
CXL_FIELDS = ["service_date", "trip_id", "route", "start_time", "headsign", "first_seen", "school", "reinstated"]
# Planned cancellations (special event, road closure, roadworks announced in TfNSW's own service alerts) are kept
# in their own log, so the cancellation logs keep their shape. Left out of the figures from PLANNED_FROM on.
PLANNED_LOG = os.path.join(DATA, "planned.csv")
PLANNED_FIELDS = ["service_date", "op", "trip_id", "route", "start_time", "reason", "alert", "tagged_at"]
ALERTS_FILE = os.path.join(DATA, "alerts.json")
PLANNED_FROM = "2026-12-22"
_PLANNED = {}   # op -> {(service_date, trip_id): reason}, loaded once per run
# Days when tracking began part-way through: only trips starting after this time are counted,
# so the rate isn't diluted by trips we never had the chance to see.
PARTIAL_DAYS = {"2026-11-26": "12:28"}
R8_DAILY = os.path.join(HIST, "r8_daily.csv")
R8_DAILY_FIELDS = ["date", "scheduled", "cancelled", "observed", "late",
                   "am_scheduled", "am_cancelled", "pm_scheduled", "pm_cancelled",
                   "longest_gap_min", "longest_gap_route",
                   "am_observed", "am_late", "pm_observed", "pm_late", "late_minutes",
                   "ontime", "anywhere_observed", "anywhere_late"]
R8_ROUTES = os.path.join(HIST, "r8_routes_daily.csv")
R8_ROUTES_FIELDS = ["date", "route", "scheduled", "cancelled", "observed", "late", "ontime"]
REGIONS_DAILY = os.path.join(HIST, "regions_daily.csv")
CDC_DAILY = os.path.join(HIST, "cdc_nb_daily.csv")
CDC_DAILY_FIELDS = ["date", "scheduled", "cancelled", "observed", "late", "ontime", "longest_gap_min"]
CDC_ROUTES = os.path.join(HIST, "cdc_nb_routes_daily.csv")
CDC_ROUTES_FIELDS = ["date", "route", "scheduled", "cancelled", "observed", "late", "ontime"]
CDC_START = os.path.join(HIST, "cdc_tracking_start.txt")
TIMETABLE = os.path.join(DATA, "timetable_today.json")
TRIP_STATS = os.path.join(DATA, "trip_stats.json")
TRIPS_HIST = os.path.join(HIST, "trips")
TRIP_STATS_DAYS = 30
CROWDED = 3                               # GTFS occupancy: 3 = standing room only, 4 = crushed, 5 = full
REGIONS_FIELDS = ["date", "code", "name", "scheduled", "cancelled", "observed", "late", "ontime"]


# ---------------------------------------------------------------- helpers
def now_syd():
    return dt.datetime.now(SYD)


def headers():
    key = os.environ.get("TFNSW_API_KEY", "").strip()
    if not key:
        sys.exit("TFNSW_API_KEY is not set (add it as a GitHub secret).")
    return {"Authorization": f"apikey {key}"}


def read_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path, obj, pretty=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"   # temp file then swap, as in write_csv
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1 if pretty else None, separators=None if pretty else (",", ":"))
    os.replace(tmp, path)


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    # Written to a temp file then swapped in, so a run stopped part-way (collect.yml time limit) never leaves half a file.
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)


def upsert_csv(path, fields, new_rows, key_fields, keep_max=()):
    """Replace rows sharing a key; for keep_max fields keep the larger value
    (protects history if the working cache was lost mid-day)."""
    existing = {tuple(r[k] for k in key_fields): r for r in read_csv(path)}
    for r in new_rows:
        k = tuple(str(r[f]) for f in key_fields)
        old = existing.get(k)
        if old:
            for f in keep_max:
                try:
                    r[f] = max(int(r[f]), int(old.get(f) or 0))
                except (TypeError, ValueError):
                    pass
        existing[k] = {f: r.get(f, "") for f in fields}
    rows = sorted(existing.values(), key=lambda r: tuple(r[k] for k in key_fields))
    write_csv(path, fields, rows)
    return rows


def hhmm_to_min(t):
    try:
        h, m = t.split(":")[:2]
        return int(h) * 60 + int(m)
    except (ValueError, AttributeError):
        return None


def min_to_hhmm(m):
    return f"{(m // 60) % 24:02d}:{m % 60:02d}"


def iso(d):
    return d.isoformat()


# ---------------------------------------------------------------- timetables
def gtfs_zip(hdr, code):
    r = requests.get(f"{API}/schedule/buses/{code}", headers=hdr, timeout=600)
    if r.status_code in (400, 404):
        return None
    r.raise_for_status()
    return zipfile.ZipFile(io.BytesIO(r.content))


def zrows(z, name):
    if name not in z.namelist():
        return
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, "utf-8-sig"))


def service_dates(z, days):
    """Return {service_id: set of ISO dates it runs} for the given days."""
    active = defaultdict(set)
    wd = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for c in zrows(z, "calendar.txt"):
        try:
            start = dt.datetime.strptime(c["start_date"], "%Y%m%d").date()
            end = dt.datetime.strptime(c["end_date"], "%Y%m%d").date()
        except (KeyError, ValueError):
            continue
        for d in days:
            if start <= d <= end and c.get(wd[d.weekday()]) == "1":
                active[c["service_id"]].add(iso(d))
    wanted = {iso(d) for d in days}
    for c in zrows(z, "calendar_dates.txt"):
        try:
            d = dt.datetime.strptime(c["date"], "%Y%m%d").date().isoformat()
        except (KeyError, ValueError):
            continue
        if d not in wanted:
            continue
        if c.get("exception_type") == "1":
            active[c["service_id"]].add(d)
        elif c.get("exception_type") == "2":
            active[c["service_id"]].discard(d)
    return active


def schedule_window():
    today = now_syd().date()
    return [today + dt.timedelta(days=i) for i in range(-SCHEDULE_DAYS_BACK, SCHEDULE_DAYS_AHEAD + 1)]


# ---------------------------------------------------------------- school bus finder data
SCHOOL_FILE = os.path.join(DATA, "school.json")
SCHOOL_WORDS = re.compile(r"\b(school|college|grammar|campus|high|ps|hs|nbsc|academy|steiner|montessori|"
                          r"(public|primary|catholic|anglican|christian)\s+(school|primary|college))\b|\bprimary$|\bhigh$", re.I)
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def encode_polyline(points):
    """Google encoded polyline (precision 5)."""
    out, plat, plon = [], 0, 0
    for lat, lon in points:
        ilat, ilon = round(lat * 1e5), round(lon * 1e5)
        for v in (ilat - plat, ilon - plon):
            v = ~(v << 1) if v < 0 else v << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1f)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        plat, plon = ilat, ilon
    return "".join(out)


def thin(points, max_points=180):
    if len(points) <= max_points:
        return points
    step = (len(points) - 1) / (max_points - 1)
    return [points[round(i * step)] for i in range(max_points)]


def school_key(name):
    """School name from a stop or headsign, e.g. 'Military Rd opp Mosman High School, Mosman' -> 'Mosman High School'."""
    base = re.split(r"\s+(?:opp|at|near|before|after|outside|nr)\s+", name.split(",")[0].strip())[-1].strip()
    if not SCHOOL_WORDS.search(base) or re.search(r"\b(st|rd|ave|street|road|church)$", base, re.I):
        return None
    return base


def school_canon(name):
    """Comparison key that treats 'Dee Why PS', 'Dee Why Public School' and 'St. Kevins Primary' style variants as one."""
    k = re.sub(r"['.]", "", name.lower())
    k = re.sub(r"\s*(&|-)\s*infants$", "", k)
    k = re.sub(r"\bps$", "public school", k)
    k = re.sub(r"\bhs$", "high school", k)
    k = re.sub(r"\b(high|primary|grammar)$", r"\1 school", k)
    k = k.replace("narabeen", "narrabeen")
    k = {"north curl curl public school": "curl curl north public school",
         "north narrabeen public school": "narrabeen north public school"}.get(k, k)
    return re.sub(r"\s+", " ", k).strip()


def tidy_schools(raw):
    """Merge name variants; show the fullest spelling."""
    groups = defaultdict(lambda: {"names": [], "stops": set()})
    for n, st in raw.items():
        g = groups[school_canon(n)]
        g["names"].append(n)
        g["stops"] |= st
    for k in list(groups):  # 'X Primary School' with no other match joins 'X Public School'
        if k.endswith(" primary school"):
            alt = k[:-len("primary school")] + "public school"
            if alt in groups and k in groups:
                groups[alt]["names"] += groups[k]["names"]
                groups[alt]["stops"] |= groups.pop(k)["stops"]
    out = {}
    for k, g in groups.items():
        best = max(g["names"], key=lambda n: (not re.search(r"\b(PS|HS|Ps)\b", n), "School" in n or "College" in n, len(n)))
        best = re.sub(r"\bPS$", "Public School", re.sub(r"\bHS$", "High School", best)).replace("Narabeen", "Narrabeen")
        out[best] = g["stops"]
    return out


NEARBY_FILE = os.path.join(DATA, "stops.json")


def build_nearby(z, school_routes, routes, active_services):
    """Stops with locations, plus each trip's stopping pattern (stop + minutes after the trip starts),
    for the Near me tab. Regular (non-school) services only; patterns are shared between trips."""
    trips = {}
    for t in zrows(z, "trips.txt"):
        if t["route_id"] in routes and t["route_id"] not in school_routes and t["service_id"] in active_services:
            trips[t["trip_id"]] = [routes[t["route_id"]], []]
    for st in zrows(z, "stop_times.txt"):
        tr = trips.get(st["trip_id"])
        if tr is None:
            continue
        m = hhmm_to_min((st.get("departure_time") or st.get("arrival_time") or "")[:5])
        try:
            tr[1].append((int(st["stop_sequence"]), st["stop_id"], m))
        except ValueError:
            pass
    used = {sid for _, seq in trips.values() for _, sid, _ in seq}
    stops = {}
    for x in zrows(z, "stops.txt"):
        if x["stop_id"] in used:
            try:
                stops[x["stop_id"]] = [(x.get("stop_name") or "").strip(), round(float(x["stop_lat"]), 5), round(float(x["stop_lon"]), 5)]
            except (KeyError, ValueError):
                pass
    stop_ids = sorted(stops)
    sidx = {s: i for i, s in enumerate(stop_ids)}
    pats, pat_id, trip_pat = [], {}, {}
    for tid, (route, seq) in trips.items():
        seq.sort()
        seq = [(sid, m) for _, sid, m in seq if sid in sidx and m is not None]
        if not seq:
            continue
        m0 = seq[0][1]
        key = (route, tuple((sidx[sid], m - m0) for sid, m in seq))
        if key not in pat_id:
            pat_id[key] = len(pats)
            pats.append([route, [x for pair in key[1] for x in pair]])
        trip_pat[tid] = pat_id[key]
    write_json(NEARBY_FILE, {"built": iso(now_syd().date()), "stops": [stops[s] for s in stop_ids],
                             "pats": pats, "trips": trip_pat})
    print(f"  near me: {len(stop_ids)} stops, {len(pats)} stopping patterns, {len(trip_pat)} trips")


def build_school(z, school_routes, routes):
    """All school services in the region, with stops, times and route shapes, for the School bus tab."""
    if not school_routes:
        return
    trips, days_by_service = {}, {}
    for c in zrows(z, "calendar.txt"):
        days_by_service[c["service_id"]] = [d for d, k in zip(DAY_NAMES, ("monday", "tuesday", "wednesday", "thursday",
                                                                            "friday", "saturday", "sunday")) if c.get(k) == "1"]
    for t in zrows(z, "trips.txt"):
        if t["route_id"] in school_routes:
            trips[t["trip_id"]] = {"route": routes.get(t["route_id"], t["route_id"]), "headsign": t.get("trip_headsign", "").strip(),
                                   "shape": t.get("shape_id", ""), "service": t["service_id"], "stops": []}
    for st in zrows(z, "stop_times.txt"):
        tr = trips.get(st["trip_id"])
        if tr is None:
            continue
        m = hhmm_to_min((st.get("departure_time") or st.get("arrival_time") or "")[:5])
        try:
            tr["stops"].append((int(st["stop_sequence"]), st["stop_id"], m))
        except ValueError:
            pass
    used_stops = {sid for tr in trips.values() for _, sid, _ in tr["stops"]}
    stops = {}
    for x in zrows(z, "stops.txt"):
        if x["stop_id"] in used_stops:
            try:
                stops[x["stop_id"]] = [(x.get("stop_name") or "").strip(), round(float(x["stop_lat"]), 5), round(float(x["stop_lon"]), 5)]
            except (ValueError, KeyError):
                pass
    stop_ids = sorted(stops)
    sidx = {sid: i for i, sid in enumerate(stop_ids)}
    shapes_wanted = {tr["shape"] for tr in trips.values() if tr["shape"]}
    shape_pts = defaultdict(list)
    for p in zrows(z, "shapes.txt"):
        if p["shape_id"] in shapes_wanted:
            try:
                shape_pts[p["shape_id"]].append((int(p["shape_pt_sequence"]), float(p["shape_pt_lat"]), float(p["shape_pt_lon"])))
            except (ValueError, KeyError):
                pass
    shape_list, shape_idx = [], {}
    for sid_, pts in shape_pts.items():
        pts.sort()
        shape_idx[sid_] = len(shape_list)
        shape_list.append(encode_polyline(thin([(a, b) for _, a, b in pts])))
    # de-duplicate identical services (same route, stops and times) running on different days
    unique = {}
    for tr in trips.values():
        tr["stops"].sort()
        seq = tuple((sidx[sid], m) for _, sid, m in tr["stops"] if sid in sidx and m is not None)
        if len(seq) < 2:
            continue
        key = (tr["route"], tr["headsign"], seq)
        u = unique.setdefault(key, {"days": set(), "shape": shape_idx.get(tr["shape"], -1)})
        u["days"].update(days_by_service.get(tr["service"], []))
    out_trips = []
    for (route, hs, seq), u in sorted(unique.items(), key=lambda kv: (kv[0][2][0][1], kv[0][0])):
        days = [d for d in DAY_NAMES if d in u["days"]]
        label = "School days" if days == DAY_NAMES[:5] or not days else " ".join(days)
        out_trips.append([route, hs, u["shape"], [list(x) for x in seq], label])
    # schools: stops whose names mention a school, plus each trip's school-end stop when the headsign names a school
    schools = defaultdict(set)
    for sid, (name, _, _) in stops.items():
        k = school_key(name)
        if k:
            schools[k].add(sidx[sid])
    for route, hs, _, seq, _ in out_trips:
        k = school_key(hs)  # headsign is the destination, so the school is the last stop
        if k:
            schools[k].add(seq[-1][0])
    schools = tidy_schools(schools)
    write_json(SCHOOL_FILE, {"built": iso(now_syd().date()), "stops": [stops[s] for s in stop_ids],
                             "schools": {k: sorted(v) for k, v in sorted(schools.items())},
                             "trips": out_trips, "shapes": shape_list})
    print(f"  school finder: {len(out_trips)} school services, {len(schools)} schools")


def nb_stop(lat, lon):
    """True if a point is inside the Northern Beaches council area outline."""
    inside, j = False, len(NB_POLY) - 1
    for i, (xi, yi) in enumerate(NB_POLY):
        xj, yj = NB_POLY[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def build_region(hdr, code, detailed):
    print(f"Downloading timetable {code}{' (detailed)' if detailed else ''}...")
    z = gtfs_zip(hdr, code)
    if z is None:
        return {"code": code, "missing": True, "v": STATIC_VERSION, "built": now_syd().isoformat(timespec="seconds")}
    agencies = {a["agency_id"]: a.get("agency_name", "") for a in zrows(z, "agency.txt")}
    routes, school = {}, []
    for r in zrows(z, "routes.txt"):
        routes[r["route_id"]] = (r.get("route_short_name") or r["route_id"]).strip()
        if is_school_route(r):
            school.append(r["route_id"])
    school_set = set(school)
    active = service_dates(z, schedule_window())
    per_date = Counter()
    trips = {}
    for t in zrows(z, "trips.txt"):
        if t["route_id"] not in routes:
            continue
        if t["route_id"] not in school_set:
            for d in active.get(t["service_id"], ()):
                per_date[d] += 1
        if detailed:
            trips[t["trip_id"]] = [t["route_id"], t.get("trip_headsign", "").strip(), "", t["service_id"]]
    out = {
        "code": code,
        "v": STATIC_VERSION,
        "built": now_syd().isoformat(timespec="seconds"),
        "agencies": agencies,
        "school_routes": school,
        "name": " / ".join(sorted(set(agencies.values()))) or code,
        "scheduled_by_date": dict(per_date),
    }
    if detailed:
        first, nb_routes = {}, set()
        all_stops, nb_stops = {}, set()
        for x in zrows(z, "stops.txt"):
            all_stops[x["stop_id"]] = (x.get("stop_name") or "").strip()
            try:
                if nb_stop(float(x["stop_lat"]), float(x["stop_lon"])):
                    nb_stops.add(x["stop_id"])
            except (KeyError, ValueError):
                pass
        for st in zrows(z, "stop_times.txt"):
            tid = st["trip_id"]
            if tid not in trips:
                continue
            try:
                seq = int(st["stop_sequence"])
            except ValueError:
                continue
            if tid not in first or seq < first[tid][0]:
                first[tid] = (seq, st.get("departure_time") or st.get("arrival_time") or "", st.get("stop_id", ""))
            if st.get("stop_id") in nb_stops:
                nb_routes.add(trips[tid][0])
        stop_names = all_stops
        for tid, (_, t, sid_) in first.items():
            trips[tid][2] = t[:5]
            trips[tid].append(stop_names.get(sid_, ""))
        out["routes"] = routes
        out["trips"] = trips
        out["services"] = {k: sorted(v) for k, v in active.items()}
        out["nb_routes"] = sorted(nb_routes - school_set)
        out["nb_v"] = NB_VERSION
        if code == HOME_CODE:
            try:
                build_school(z, school_set, routes)
            except Exception as exc:  # the school finder is a bonus; never break tracking
                print("school data not built:", exc)
            try:
                build_nearby(z, school_set, routes, set(active))
            except Exception as exc:  # the Near me tab is a bonus; never break tracking
                print("near me data not built:", exc)
    print(f"  {out['name']}: {len(routes)} routes" + (f", {len(out.get('nb_routes', []))} through the Northern Beaches" if detailed else ""))
    return out


def load_regions(hdr):
    os.makedirs(STATIC_DIR, exist_ok=True)
    regions, downloads = {}, 0
    for code in [HOME_CODE] + [c for c in REGION_CODES if c != HOME_CODE]:
        path = os.path.join(STATIC_DIR, f"{code}.json")
        cached = read_json(path, None)
        home = code == HOME_CODE
        detailed = code in DETAILED
        max_age = HOME_MAX_AGE_DAYS if detailed else OTHER_MAX_AGE_DAYS
        stale = True
        if cached:
            try:
                stale = (cached.get("v") != STATIC_VERSION or (detailed and cached.get("nb_v") != NB_VERSION) or
                         (now_syd() - dt.datetime.fromisoformat(cached["built"])).days >= max_age)
            except (KeyError, ValueError):
                pass
        if stale and (detailed or downloads < MAX_REGION_DOWNLOADS_PER_RUN):
            try:
                fresh = build_region(hdr, code, detailed=detailed)
                write_json(path, fresh)
                cached = fresh
                if not home:
                    downloads += 1
            except Exception as exc:  # keep going with whatever we had
                print(f"  could not refresh {code}: {exc}")
                if home and not cached:
                    raise
        if cached and not cached.get("missing"):
            regions[code] = cached
    return regions


# ---------------------------------------------------------------- realtime
def trip_delay(tu):
    if tu.HasField("delay"):
        return tu.delay
    for stu in tu.stop_time_update:
        if stu.HasField("departure") and stu.departure.HasField("delay"):
            return stu.departure.delay
        if stu.HasField("arrival") and stu.arrival.HasField("delay"):
            return stu.arrival.delay
    return None


def trip_start_delay(tu):
    """Delay leaving the first stop (stop_sequence 1), as Transport for NSW measures on-time running."""
    for stu in tu.stop_time_update:
        if stu.stop_sequence == 1:
            if stu.HasField("departure") and stu.departure.HasField("delay"):
                return stu.departure.delay
            if stu.HasField("arrival") and stu.arrival.HasField("delay"):
                return stu.arrival.delay
    return None


def service_date(feed_date, feed_start, static_start, today):
    """After-midnight trips (timetabled 24:xx+) belong to the previous day's service; the feed
    sometimes labels them with the calendar date instead."""
    sdate = feed_date or today
    feed_hour = int(feed_start[:2]) if feed_start[:2].isdigit() else None
    if static_start[:2].isdigit() and int(static_start[:2]) >= 24 and (
            (feed_hour is not None and feed_hour < 4) or
            (feed_hour is None and sdate == today and now_syd().hour < 8)):
        sdate = (dt.datetime.strptime(sdate, "%Y%m%d") - dt.timedelta(days=1)).strftime("%Y%m%d")
    return f"{sdate[:4]}-{sdate[4:6]}-{sdate[6:8]}"


FLEET_FILE = os.path.join(DATA, "fleet.json")
DEPOT_FILE = os.path.join(DATA, "depots.json")              # fleet number -> depot, for the site
DEPOT_VOTES = os.path.join(HIST, "depot_votes.json")        # daily evidence the depot guess is built from
DEPOT_MANUAL = os.path.join(DATA, "depots_manual.json")     # hand-confirmed depots, e.g. {"1666": "Mona Vale"}: always win
DEPOTS = {"V": ("Brookvale", -33.766419, 151.269782), "F": ("Mona Vale", -33.67454, 151.30756),
          "N": ("North Sydney", -33.82891, 151.21856)}
DEPOT_DAYS = 21                           # how many days of evidence to weigh
DEPOT_MEMORY = os.path.join(HIST, "depot_memory.json")      # every bus ever placed: depot, how sure, date. Never pruned
ROUTE_DEPOTS = os.path.join(HIST, "route_depots.json")      # route -> date -> depot counts, from buses we're sure of
NET_SNAPSHOT = os.path.join(HIST, "network_snapshot.json")  # yesterday's routes per operator, to spot TfNSW changes
NET_CHANGES = os.path.join(HIST, "network_changes.json")    # log of spotted changes (routes, operators, depots), 120 days


def log_change(key, kind, text):
    """Add a spotted change to the log once (same key isn't repeated within 30 days)."""
    log = read_json(NET_CHANGES, [])
    today = iso(now_syd().date())
    if any(c.get("key") == key and c.get("date", "") > iso(now_syd().date() - dt.timedelta(days=30)) for c in log):
        return
    log.append({"date": today, "kind": kind, "key": key, "text": text})
    keep = iso(now_syd().date() - dt.timedelta(days=120))
    write_json(NET_CHANGES, [c for c in log if c.get("date", "") >= keep])
    print("network change:", text)


def check_network(regions):
    """Once a day, compare TfNSW's timetables with yesterday's: routes added to or dropped from Keolis Region 8,
    CDC routes starting or stopping through the Beaches, and a dropped Keolis route turning up under another operator.
    The tracker already follows the timetables automatically; this just records what changed so it gets noticed."""
    home, cross = regions.get(HOME_CODE) or {}, regions.get(CROSS_CODE) or {}
    if home.get("missing") or not home.get("routes"):
        return   # timetable download failed: say nothing rather than report every route as gone
    today = iso(now_syd().date())
    snap = read_json(NET_SNAPSHOT, {})
    if snap.get("date") == today:
        return
    school = set(home.get("school_routes", []))
    names = lambda reg, ids: {reg["routes"].get(r, r) for r in ids}
    r8 = sorted(names(home, [r for r in home["routes"] if r not in school]))
    cdc = sorted(names(cross, cross.get("nb_routes", []))) if cross.get("routes") and not cross.get("missing") else None
    agencies = {code: sorted(set((reg.get("agencies") or {}).values())) for code, reg in regions.items() if reg.get("agencies")}
    new = {"date": today, "r8": r8, "cdc_nb": cdc, "agencies": agencies}
    old_r8 = set(snap.get("r8") or [])
    if old_r8 and len(r8) >= 0.5 * len(old_r8):   # guard against a half-downloaded timetable
        added, gone = set(r8) - old_r8, old_r8 - set(r8)
        for r in sorted(added):
            log_change(f"r8+{r}", "route", f"Route {r} added to Keolis Region 8 timetables")
        for r in sorted(gone):
            where = [reg.get("name") or code for code, reg in regions.items()
                     if code != HOME_CODE and r in set((reg.get("routes") or {}).values())]
            log_change(f"r8-{r}", "operator" if where else "route",
                       f"Route {r} no longer in Keolis Region 8 timetables" + (f"; now listed under {', '.join(where[:3])}" if where else ""))
    if cdc is not None and snap.get("cdc_nb") is not None:
        for r in sorted(set(cdc) - set(snap["cdc_nb"])):
            log_change(f"cdc+{r}", "route", f"CDC route {r} now runs through the Northern Beaches (tracked automatically)")
        for r in sorted(set(snap["cdc_nb"]) - set(cdc)):
            log_change(f"cdc-{r}", "route", f"CDC route {r} no longer runs through the Northern Beaches")
    for code, names_now in agencies.items():
        before = (snap.get("agencies") or {}).get(code)
        if before and before != names_now and code in DETAILED:
            log_change(f"ag-{code}-{'|'.join(names_now)}", "operator",
                       f"Operator for {code} changed in TfNSW data: {', '.join(before)} -> {', '.join(names_now)}")
    write_json(NET_SNAPSHOT, new)
DEPOT_SEEN = set()                        # (fleet number, depot code) seen parked at / leaving a depot this run
VIDS = {}                                 # fleet number -> feed vehicle id, from buses on Keolis / CDC trips
OFFTRIP = {}                              # fleet number -> [vehicle id, lat, lon, unix time] for buses reporting no passenger trip
OFFTRIP_RAW = {}                          # fleet number -> (trip id, route id) as the feed gave them, for off-trip buses
UNTRACKED_DIR = os.path.join(HIST, "untracked")   # daily log of Keolis buses moving on the road with no known trip
UNTRACKED_EVERY_S = 180                   # log each bus at most every 3 minutes
UNTRACKED_BOX = (-33.87, -33.56, 151.15, 151.36)   # lat min/max, lon min/max: Northern Beaches + Lower North Shore
POSITIONS_DIR = os.path.join(HIST, "positions")   # every Keolis bus's GPS each run, for the depot tracker time-lapse
POSITIONS_KEEP_DAYS = 7
# The position log is public, so buses are logged under a code, not their fleet number (from 11 Dec 2026):
# a keyed hash of day + fleet number, the same all day (so the time-lapse can follow a dot) but new each day and
# not reversible without the secret key, so no bus or driver can be followed from this file.
_POS_KEY = (os.environ.get("POSITIONS_SALT") or os.environ.get("TFNSW_API_KEY") or "").encode() or os.urandom(16)


def pos_code(day, label):
    return "x" + hmac.new(_POS_KEY, f"{day}|{label}".encode(), hashlib.sha256).hexdigest()[:8]


def anonymise_files(folder, cols=("bus",)):
    """Rewrite any day file in folder that still holds fleet numbers in cols, using the day's codes instead.
    Used for the position log (from 11 Dec 2026) and the untracked-bus log (from 11 Dec 2026)."""
    if not os.path.isdir(folder):
        return
    for fn in sorted(os.listdir(folder)):
        if not fn.endswith(".csv") or not re.match(r"\d{4}-\d{2}-\d{2}", fn):
            continue
        path, day = os.path.join(folder, fn), fn[:10]
        with open(path, newline="") as f:
            rows = list(csv.reader(f))
        if len(rows) < 2:
            continue
        idx = [rows[0].index(c) for c in cols if c in rows[0]]
        todo = [(r, i) for r in rows[1:] for i in idx if len(r) > i and r[i] and not r[i].startswith("x")]
        if not todo:
            continue
        for r, i in todo:
            r[i] = pos_code(day, r[i])
        with open(path + ".tmp", "w", newline="") as f:
            csv.writer(f).writerows(rows)
        os.replace(path + ".tmp", path)


def anonymise_position_files():
    anonymise_files(POSITIONS_DIR)


LASTPOS_MINUTES = 30                      # keep showing a bus's last known position for this long
VEH_FEED = {"ok": False}   # set True when this run read the vehicle positions feed; ghost buses rely on it
GHOST_AFTER_MIN = 5        # a trip this many minutes past departure, not cancelled, with no bus seen = ghost bus
GHOSTS_DAILY = os.path.join(HIST, "ghosts_daily.csv")
# From this service day, a ghost trip isn't counted if Keolis ran a replacement for it: the feed shows a bus on
# a trip id the timetable doesn't have, made of a timetabled trip's id plus "_2" (e.g. 2590075_2), on the same
# route and direction, first seen from 5 min before to 20 min after the ghost trip was due. Each replacement
# clears at most one ghost (the closest in time). 7 Dec 2026 had 3 such cases out of 140 ghosts.
REPLACED_FROM = "2026-12-09"
REPLACE_BEFORE_MIN, REPLACE_AFTER_MIN = 5, 20
REPLACEMENTS = {}   # (service date, feed trip id) -> [timetabled base trip id, fleet number, unix time], this run
GHOSTS_FIELDS = ["date", "due", "ghosts", "since", "cdc_due", "cdc_ghosts"]
NIGHT_GHOST_UNTIL_H = 4    # keep checking yesterday's late-night trips (incl. 24:xx ones) until 4am
# Checked corrections to past ghosts_daily.csv rows, re-applied on every write so a collector run working from
# an older copy of the file can't put the wrong figure back. 5 Dec: 51 of 137 "ghosts" had a bus reporting on
# the trip (see CHANGELOG); the corrected per-trip file data/history/trips/2026-12-05.csv.gz has 86.
GHOST_CORRECTIONS = {"2026-12-05": {"ghosts": 86}}
BUS_SEEN_ONTIME_FROM = "2026-12-06"   # from this day, on time / late only counts trips a bus reported its position on
GAPS_BY_STOP_FROM = "2026-12-07"      # from this day, "longest wait" counts any bus on the route from the same first stop
# From this service day, a past day's Keolis rows (r8_daily, r8_routes_daily, regions_daily) are locked once its
# per-trip file data/history/trips/<day>.csv.gz has been saved (after 4am next morning). Before, yesterday was
# re-worked on every run until midnight from the *current* timetable, so a new TfNSW timetable could drop trips
# that had already run (6 Dec lost 7 night trips that ran when the 2:54pm 7 Dec job loaded a new timetable).
FREEZE_DAYS_FROM = "2026-12-07"
# Checked corrections to past Keolis rows, re-applied after every run (same idea as GHOST_CORRECTIONS).
# 6 Dec: the rows as they stood before 2:54pm 7 Dec, matching data/history/trips/2026-12-06.csv.gz (2,455 trips).
ROW_CORRECTIONS = [
    ("r8_daily", {"date": "2026-12-06"}, {"scheduled": "2455", "observed": "2382", "ontime": "2237",
                                          "anywhere_observed": "2383", "anywhere_late": "741"}),
    ("r8_routes", {"date": "2026-12-06", "route": "144"}, {"scheduled": "246", "observed": "238", "ontime": "217"}),
    ("r8_routes", {"date": "2026-12-06", "route": "199"}, {"scheduled": "209", "observed": "193", "ontime": "182"}),
    ("r8_routes", {"date": "2026-12-06", "route": "BN1"}, {"scheduled": "20", "observed": "19", "ontime": "19"}),
    ("regions", {"date": "2026-12-06", "code": "GSBC008"}, {"scheduled": "2455"}),
    # 14, 17 and 20 Dec (corrected 21 Dec 2026): overnight, a collector run that had been stuck for hours saved an
    # older copy of these rows over the newer ones just before the day locked, so late-night trips (mostly BN1)
    # were missing. Put back from the saved per-trip files data/history/trips/<day>.csv.gz, which were complete.
    ("r8_daily", {"date": "2026-12-14"}, {"scheduled": "3453", "cancelled": "152", "observed": "3023", "late": "166", "ontime": "2857", "am_scheduled": "800", "am_cancelled": "58", "pm_scheduled": "765", "pm_cancelled": "34", "am_observed": "710", "am_late": "34", "pm_observed": "695", "pm_late": "48", "late_minutes": "2787"}),
    ("r8_routes", {"date": "2026-12-14", "route": "100"}, {"scheduled": "184", "cancelled": "11", "observed": "167", "late": "10", "ontime": "157"}),
    ("r8_routes", {"date": "2026-12-14", "route": "114"}, {"scheduled": "133", "cancelled": "8", "observed": "115", "late": "9", "ontime": "106"}),
    ("r8_routes", {"date": "2026-12-14", "route": "144"}, {"scheduled": "218", "cancelled": "19", "observed": "175", "late": "7", "ontime": "168"}),
    ("r8_routes", {"date": "2026-12-14", "route": "156"}, {"scheduled": "81", "cancelled": "1", "observed": "78", "late": "7", "ontime": "71"}),
    ("r8_routes", {"date": "2026-12-14", "route": "160X"}, {"scheduled": "214", "cancelled": "16", "observed": "169", "late": "13", "ontime": "156"}),
    ("r8_routes", {"date": "2026-12-14", "route": "162"}, {"scheduled": "72", "cancelled": "5", "observed": "63", "late": "3", "ontime": "60"}),
    ("r8_routes", {"date": "2026-12-14", "route": "166"}, {"scheduled": "144", "cancelled": "11", "observed": "125", "late": "2", "ontime": "123"}),
    ("r8_routes", {"date": "2026-12-14", "route": "167"}, {"scheduled": "95", "cancelled": "2", "observed": "80", "late": "11", "ontime": "69"}),
    ("r8_routes", {"date": "2026-12-14", "route": "172X"}, {"scheduled": "87", "cancelled": "3", "observed": "73", "late": "6", "ontime": "67"}),
    ("r8_routes", {"date": "2026-12-14", "route": "173X"}, {"scheduled": "103", "cancelled": "3", "observed": "90", "late": "8", "ontime": "82"}),
    ("r8_routes", {"date": "2026-12-14", "route": "178"}, {"scheduled": "114", "cancelled": "1", "observed": "110", "late": "3", "ontime": "107"}),
    ("r8_routes", {"date": "2026-12-14", "route": "179"}, {"scheduled": "90", "cancelled": "2", "observed": "77", "late": "2", "ontime": "75"}),
    ("r8_routes", {"date": "2026-12-14", "route": "180"}, {"scheduled": "85", "cancelled": "3", "observed": "73", "late": "0", "ontime": "73"}),
    ("r8_routes", {"date": "2026-12-14", "route": "185"}, {"scheduled": "92", "cancelled": "3", "observed": "80", "late": "4", "ontime": "76"}),
    ("r8_routes", {"date": "2026-12-14", "route": "199"}, {"scheduled": "225", "cancelled": "7", "observed": "201", "late": "9", "ontime": "192"}),
    ("r8_routes", {"date": "2026-12-14", "route": "225"}, {"scheduled": "110", "cancelled": "0", "observed": "104", "late": "1", "ontime": "103"}),
    ("r8_routes", {"date": "2026-12-14", "route": "230"}, {"scheduled": "166", "cancelled": "7", "observed": "141", "late": "11", "ontime": "130"}),
    ("r8_routes", {"date": "2026-12-14", "route": "280"}, {"scheduled": "91", "cancelled": "12", "observed": "74", "late": "6", "ontime": "68"}),
    ("r8_routes", {"date": "2026-12-14", "route": "B1"}, {"scheduled": "391", "cancelled": "8", "observed": "361", "late": "17", "ontime": "344"}),
    ("r8_routes", {"date": "2026-12-14", "route": "BN1"}, {"scheduled": "20", "cancelled": "0", "observed": "1", "late": "0", "ontime": "1"}),
    ("r8_daily", {"date": "2026-12-17"}, {"scheduled": "3456", "cancelled": "113", "observed": "3201", "late": "171", "ontime": "3030", "am_scheduled": "800", "am_cancelled": "41", "pm_scheduled": "765", "pm_cancelled": "23", "am_observed": "723", "am_late": "21", "pm_observed": "711", "pm_late": "38", "late_minutes": "1982"}),
    ("r8_routes", {"date": "2026-12-17", "route": "199"}, {"scheduled": "225", "cancelled": "8", "observed": "212", "late": "9", "ontime": "203"}),
    ("r8_routes", {"date": "2026-12-17", "route": "BN1"}, {"scheduled": "20", "cancelled": "0", "observed": "18", "late": "1", "ontime": "17"}),
    ("r8_daily", {"date": "2026-12-20"}, {"scheduled": "2455", "cancelled": "29", "observed": "2307", "late": "84", "ontime": "2223", "am_scheduled": "311", "am_cancelled": "8", "pm_scheduled": "445", "pm_cancelled": "5", "am_observed": "294", "am_late": "3", "pm_observed": "412", "pm_late": "21", "late_minutes": "1370"}),
    ("r8_routes", {"date": "2026-12-20", "route": "BN1"}, {"scheduled": "20", "cancelled": "0", "observed": "19", "late": "1", "ontime": "18"}),
]
VEHICLES = {}   # (service date, trip id as used on the site) -> [fleet number, lat, lon, unix time], filled by read_occupancy
SEEN_TRIPS = set()   # (service date, trip id as used on the site): any bus in the vehicle feed on that trip, even one
                     # reporting no fleet number or position. Used so those trips are never counted as ghost buses.
VEHMODEL = {}   # fleet number -> TfNSW vehicle details (make~chassis~body maker~body, air-con...), from buses on our trips
VEHICLE_FILE = os.path.join(DATA, "vehicles.json")          # fleet number -> bus details for "Find a bus". Never pruned


def _varint(b, i):
    n = shift = 0
    while True:
        c = b[i]; i += 1
        n |= (c & 0x7F) << shift
        if c < 0x80:
            return n, i
        shift += 7


def _fields(b):
    """Yield (field number, wire type, value) from raw protobuf bytes."""
    i = 0
    while i < len(b):
        key, i = _varint(b, i)
        f, w = key >> 3, key & 7
        if w == 0:
            v, i = _varint(b, i)
        elif w == 2:
            ln, i = _varint(b, i)
            v, i = b[i:i + ln], i + ln
        elif w == 1:
            v, i = b[i:i + 8], i + 8
        elif w == 5:
            v, i = b[i:i + 4], i + 4
        else:
            return
        yield f, w, v


def tfnsw_vehicle(vd):
    """TfNSW's extension 1007 on VehicleDescriptor: air_conditioned=1, wheelchair_accessible=2, vehicle_model=3
    ("Volvo~B7RLE~Volgren~CR221"), special_vehicle_attributes=5. Read from the raw bytes, so no extra proto needed."""
    try:
        for f, w, v in _fields(vd.SerializeToString()):
            if f == 1007 and w == 2:
                out = {}
                for g, gw, gv in _fields(v):
                    if g == 1 and gw == 0:
                        out["ac"] = int(gv)
                    elif g == 2 and gw == 0:
                        out["wc"] = int(gv)
                    elif g == 3 and gw == 2:
                        out["m"] = gv.decode("utf-8", "replace").strip()
                    elif g == 5 and gw == 0 and gv:
                        out["sp"] = int(gv)
                return out
    except Exception:
        pass
    return {}


def read_occupancy(hdr, home, cross=None):
    """How full each Northern Beaches bus is right now (where the bus reports it). Also notes which
    bus (fleet number, e.g. 1666) is running each Keolis / CDC trip, and where it is, in VEHICLES."""
    try:
        r = requests.get(f"{API}/vehiclepos/buses", headers=hdr, timeout=120)
        r.raise_for_status()
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(r.content)
    except Exception as exc:
        print("occupancy feed unavailable:", exc)
        return {}
    VEH_FEED["ok"] = True
    today = now_syd().strftime("%Y%m%d")
    cross_trips = (cross or {}).get("trips", {})
    out = {}
    for e in feed.entity:
        if not e.HasField("vehicle"):
            continue
        v = e.vehicle
        tid = v.trip.trip_id
        info, pre = home["trips"].get(tid), ""
        if not info and tid in cross_trips:
            info, pre = cross_trips[tid], "c:"
        if not info:
            label = (v.vehicle.label or "").strip()
            base = tid.rsplit("_", 1)[0] if "_" in (tid or "") else ""
            if base and base in home["trips"] and label and v.HasField("position"):
                # replacement run of a timetabled trip (e.g. 2590075_2): may stand in for a ghost trip
                d = service_date(v.trip.start_date, v.trip.start_time, home["trips"][base][2], today)
                REPLACEMENTS[(d, tid)] = [base, label, int(v.timestamp or 0)]
            if label and v.HasField("position"):   # a bus not on a passenger trip (layover, running dead, depot)
                OFFTRIP[label] = [(v.vehicle.id or "").strip(), round(v.position.latitude, 5),
                                  round(v.position.longitude, 5), int(v.timestamp or 0)]
                OFFTRIP_RAW[label] = ((v.trip.trip_id or "").strip(), (v.trip.route_id or "").strip())
                for code, (_, dlat, dlon) in DEPOTS.items():
                    if km_between(v.position.latitude, v.position.longitude, dlat, dlon) <= 0.25:
                        DEPOT_SEEN.add((label, code))
            continue
        d = service_date(v.trip.start_date, v.trip.start_time, info[2], today)
        SEEN_TRIPS.add((d, pre + tid))
        label = (v.vehicle.label or "").strip()
        if label and (v.vehicle.id or "").strip():
            VIDS[label] = v.vehicle.id.strip()
        if label:
            desc = tfnsw_vehicle(v.vehicle)
            if desc:
                VEHMODEL[label] = dict(desc, op="c" if pre else "k")
        if label and v.HasField("position"):
            VEHICLES[(d, pre + tid)] = [label, round(v.position.latitude, 5), round(v.position.longitude, 5), int(v.timestamp or 0)]
        if not pre and v.HasField("occupancy_status"):
            out[(d, tid)] = int(v.occupancy_status)
    return out


def log_untracked(today):
    """Ghost-bus check (from 6 Dec 2026): log buses that are out on the road in the Northern Beaches /
    Lower North Shore area but not attached to any known passenger trip (no trip, or a trip id missing from
    our timetable). If such a bus is moving along a route when a "ghost" trip was due, the trip probably ran
    without being logged. Data only: nothing published is worked out from this yet.
    Buses move between depots and regions, so nothing is assumed from one day's fleet: every off-trip bus in
    the area is logged, with an "op" column saying what we know of it (k = ran a Keolis trip today, same
    vehicle id; k? = Keolis in our bus memory but not seen on a trip today; c = CDC; ? = not known, e.g. a bus
    just moved in from another region). Buses at a Keolis depot are skipped; a bus parked anywhere else is
    logged at most every 30 minutes unless it moves. Buses are logged under a daily code (pos_code)."""
    try:   # from 11 Dec 2026 the log uses a daily code per bus, never its fleet number (older days converted)
        anonymise_files(UNTRACKED_DIR, ("bus", "device_was_bus"))
    except Exception as exc:
        print("untracked-bus log not converted:", exc)
    state = load_state(today)
    keolis_today = set(state.get("fleet", {}).values())
    vids = state.get("vids", {})
    known = (read_json(VEHICLE_FILE, {}) or {}).get("buses", {})
    last = state.setdefault("untracked_last", {})
    rows = []
    for label, (vid, lat, lon, ts) in OFFTRIP.items():
        if not (UNTRACKED_BOX[0] <= lat <= UNTRACKED_BOX[1] and UNTRACKED_BOX[2] <= lon <= UNTRACKED_BOX[3]):
            continue
        if any(km_between(lat, lon, dlat, dlon) <= 0.4 for _, dlat, dlon in DEPOTS.values()):
            continue
        tid0, rid0 = OFFTRIP_RAW.get(label, ("", ""))
        if rid0 and not rid0.startswith("2508_"):
            continue   # another operator's bus in service on its own route (e.g. passing through North Sydney): not ours
        key = label
        p = last.get(key)
        if p:
            moved = km_between(lat, lon, p[1], p[2]) >= 0.15
            if ts - p[0] < UNTRACKED_EVERY_S or (not moved and ts - p[0] < 1800):
                continue
        last[key] = [ts, lat, lon]
        if label in keolis_today:   # device ids change from trip to trip, so match on fleet number only
            op = "k"
        else:
            op = {"k": "k?", "c": "c"}.get((known.get(label) or {}).get("op"), "?")
        tid, rid = OFFTRIP_RAW.get(label, ("", ""))
        rows.append({"time": dt.datetime.fromtimestamp(ts, SYD).strftime("%H:%M:%S"), "bus": pos_code(today, label), "op": op,
                     "lat": lat, "lon": lon, "feed_trip": tid, "feed_route": rid})
    if rows:
        os.makedirs(UNTRACKED_DIR, exist_ok=True)
        path = os.path.join(UNTRACKED_DIR, f"{today}.csv")
        if os.path.exists(path):   # a file started by the first version (no "op" column): keep it aside
            with open(path) as f:
                if "op" not in f.readline().split(","):
                    os.replace(path, path.replace(".csv", "-v1.csv"))
        new = not os.path.exists(path)
        with open(path, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["time", "bus", "op", "lat", "lon", "feed_trip", "feed_route"])
            if new:
                w.writeheader()
            w.writerows(rows)
        save_state(today, state)

def log_positions(today):
    """Depot time-lapse (from 8 Dec 2026): one row per Keolis bus seen in the feed this run, on a trip or not,
    with its depot and how old its GPS fix is. A bus whose tracker goes dark simply stops appearing, or its fix
    goes stale. Data only: nothing published is worked out from this. Kept for POSITIONS_KEEP_DAYS days.
    Buses are logged under a daily code (pos_code), never their fleet number."""
    try:
        anonymise_position_files()
    except Exception as exc:
        print("position log tidy failed:", exc)
    state = load_state(today)
    keolis = set(state.get("fleet", {}).values())
    known = (read_json(VEHICLE_FILE, {}) or {}).get("buses", {})
    depots = (read_json(DEPOT_FILE, {}) or {}).get("buses", {})
    now = now_syd()
    nowts = int(now.timestamp())
    seen = {}
    for (d, tid), (label, lat, lon, ts) in VEHICLES.items():
        if tid.startswith("c:"):
            continue
        if label not in seen or ts > seen[label][2]:
            seen[label] = (lat, lon, ts, 1)
    for label, (vid, lat, lon, ts) in OFFTRIP.items():
        if label in seen:
            continue
        rid = OFFTRIP_RAW.get(label, ("", ""))[1]
        if rid and not rid.startswith("2508_"):
            continue
        if label in keolis or (known.get(label) or {}).get("op") == "k":
            seen[label] = (lat, lon, ts, 0)
    if not seen:
        return
    os.makedirs(POSITIONS_DIR, exist_ok=True)
    path = os.path.join(POSITIONS_DIR, f"{today}.csv")
    new = not os.path.exists(path)
    stamp = now.strftime("%H:%M:%S")
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "bus", "depot", "lat", "lon", "gps_age_s", "on_trip"])
        for label in sorted(seen):
            lat, lon, ts, on = seen[label]
            dep = (depots.get(label) or [""])[0]
            w.writerow([stamp, pos_code(today, label), dep, lat, lon, max(nowts - ts, 0) if ts else "", on])
    if new:   # first file of a day: drop old days
        cutoff = iso(dt.date.fromisoformat(today) - dt.timedelta(days=POSITIONS_KEEP_DAYS))
        for fn in os.listdir(POSITIONS_DIR):
            if fn.endswith(".csv") and fn[:10] < cutoff:
                os.remove(os.path.join(POSITIONS_DIR, fn))


def write_fleet(today):
    """data/fleet.json: buses on the road now (fleet number -> trip and position), and which bus ran
    each trip today, so the site can look up a bus by number or a trip by bus."""
    state = load_state(today)
    trips = state.setdefault("fleet", {})
    now = {}
    yday_ = iso(dt.date.fromisoformat(today) - dt.timedelta(days=1))
    for (d, tid), (label, lat, lon, ts) in VEHICLES.items():
        if d != today:
            if d == yday_ and now_syd().hour < NIGHT_GHOST_UNTIL_H and label not in now:
                now[label] = [tid, lat, lon, ts]   # on last night's after-midnight trip: still show it
            continue
        trips[tid] = label
        old = now.get(label)
        if not old or ts > old[3]:   # a bus can briefly report two trips at a changeover: keep the newest
            now[label] = [tid, lat, lon, ts]
    # Buses that ran a trip today but aren't on one this minute (layover, between trips): still show where
    # they are. The feed's vehicle id must match the one seen on its trips, so another operator's bus with
    # the same fleet number is never mixed up with it.
    vids = state.setdefault("vids", {})
    try:   # ghost-bus check: note when a fleet number starts reporting with a different device id, or a device
        # id moves to another fleet number (e.g. a driver console swapped over to another bus). Data only.
        by_vid = {v: k for k, v in vids.items()}
        swaps = []
        for label, vid in VIDS.items():
            old_vid, old_label = vids.get(label), by_vid.get(vid)
            if (old_vid and old_vid != vid) or (old_label and old_label != label):
                p = (VEHICLES.get(next((k for k, v in VEHICLES.items() if v[0] == label), None)) or [None, "", ""])
                swaps.append({"time": now_syd().strftime("%H:%M:%S"), "bus": label, "device": vid,
                              "bus_had_device": old_vid or "", "device_was_bus": old_label or "",
                              "lat": p[1], "lon": p[2]})
        if swaps and False:   # switched off 7 Dec 2026: the feed's device id changes on every trip, so this only made noise
            os.makedirs(UNTRACKED_DIR, exist_ok=True)
            path = os.path.join(UNTRACKED_DIR, f"{today}-swaps.csv")
            new = not os.path.exists(path)
            with open(path, "a", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(swaps[0]))
                if new:
                    w.writeheader()
                w.writerows(swaps)
    except Exception as exc:
        print("swap log not written:", exc)
    vids.update(VIDS)
    ran = set(trips.values())
    for label, (vid, lat, lon, ts) in OFFTRIP.items():
        if label in ran and label not in now and vid and vids.get(label) == vid:
            now[label] = ["", lat, lon, ts]
    # A bus missing from this snapshot of the feed: show its last known position for a while.
    last = state.setdefault("lastpos", {})
    cutoff = int(now_syd().timestamp()) - LASTPOS_MINUTES * 60
    for label, p in list(last.items()):
        if p[3] < cutoff:
            del last[label]
        elif label not in now:
            now[label] = ["" if p[3] < cutoff + (LASTPOS_MINUTES - 10) * 60 else p[0]] + p[1:]
    last.update(now)
    state["seen"] = sorted(set(state.get("seen", [])) | {t for d, t in SEEN_TRIPS if d == today})
    save_state(today, state)
    # After midnight, buses still on yesterday's late-night trips (timetabled 24:xx) carry yesterday's
    # service date. Note them in yesterday's record too, so the ghost-bus check can see they ran.
    yday = iso(dt.date.fromisoformat(today) - dt.timedelta(days=1))
    if now_syd().hour < NIGHT_GHOST_UNTIL_H and any(d == yday for d, _ in SEEN_TRIPS):
        ys = load_state(yday)
        yf = ys.setdefault("fleet", {})
        for (d, tid), (label, *_r) in VEHICLES.items():
            if d == yday:
                yf[tid] = label
        ys["seen"] = sorted(set(ys.get("seen", [])) | {t for d, t in SEEN_TRIPS if d == yday})
        save_state(yday, ys)
    write_json(FLEET_FILE, {"date": today, "updated": now_syd().isoformat(timespec="seconds"), "now": now, "trips": trips})
    if VEHMODEL:   # bus make / model / type for "Find a bus": kept for every bus ever seen
        known = read_json(VEHICLE_FILE, {}).get("buses", {})
        changed = False
        for label, desc in VEHMODEL.items():
            rec = dict(desc, on=today)
            if {k: v for k, v in known.get(label, {}).items() if k != "on"} != desc or known.get(label, {}).get("on") != today:
                known[label] = rec
                changed = True
        if changed:
            write_json(VEHICLE_FILE, {"updated": now_syd().isoformat(timespec="seconds"), "buses": known})
    try:   # depots are an extra on top of the bus finder
        write_depots(today, trips)
    except Exception as exc:
        print("depots not worked out:", exc)


def km_between(lat1, lon1, lat2, lon2):
    return math.hypot((lat1 - lat2) * 111.0, (lon1 - lon2) * 92.5)   # close enough at Sydney's latitude


def depot_zone(lat, lon):
    """Which depot's patch a terminus is in, or None where it says nothing (the CBD, Chatswood and beyond).
    Mona Vale runs the routes north of Narrabeen, North Sydney the lower north shore, Brookvale the rest."""
    if lat > -33.712:
        return "F"
    if lat < -33.851:
        return None
    _, nlat, nlon = DEPOTS["N"]
    if km_between(lat, lon, nlat, nlon) <= 4:
        return "N"
    _, blat, blon = DEPOTS["V"]
    if km_between(lat, lon, blat, blon) <= 9:
        return "V"
    return None


def write_depots(today, trips):
    """Work out which depot each Keolis bus runs from. Buses start and finish the day near their depot, so
    each day the first trip's starting point and the last trip's end point each give one vote; a bus seen
    sitting at a depot between trips gives a stronger vote. The guess comes from the last few weeks of votes.
    Anything in data/depots_manual.json overrides the guess."""
    stops = read_json(NEARBY_FILE, None)
    if not stops or not stops.get("trips"):
        return
    pats, pts, tix = stops["pats"], stops["stops"], stops["trips"]
    per_bus = defaultdict(list)
    for tid, bus in trips.items():
        if tid in tix:   # CDC ("c:") and school trips aren't in the Keolis stop patterns
            flat = pats[tix[tid]][1]
            if flat:
                per_bus[bus].append((tid, flat))
    votes = read_json(DEPOT_VOTES, {})
    for bus, ts in per_bus.items():
        starts = []
        for tid, flat in ts:
            info = HOME_TRIPS.get(tid)
            starts.append((hhmm_to_min(info[2]) if info and info[2] else 9999, flat))
        starts.sort(key=lambda x: x[0])
        day = Counter()
        a, z = pts[starts[0][1][0]], pts[starts[-1][1][-2]]
        for p in (a, z):
            c = depot_zone(p[1], p[2])
            if c:
                day[c] += 1
        old = votes.get(bus, {}).get(today, {})
        for c in DEPOTS:   # depot sightings already logged today are kept
            if old.get(c + "!"):
                day[c + "!"] = 1
        votes.setdefault(bus, {})[today] = dict(day)
    for bus, code in DEPOT_SEEN:
        if bus in votes or bus in per_bus:
            votes.setdefault(bus, {}).setdefault(today, {})[code + "!"] = 1
    cutoff = iso(now_syd().date() - dt.timedelta(days=DEPOT_DAYS))
    out, leaning = {}, {}
    for bus in list(votes):
        votes[bus] = {d: v for d, v in votes[bus].items() if d > cutoff}
        if not votes[bus]:
            del votes[bus]
            continue
        score, seen = Counter(), Counter()
        for v in votes[bus].values():
            for k, n in v.items():
                if k.endswith("!"):
                    seen[k[0]] += 1
                    score[k[0]] += 4 * n
                else:
                    score[k] += n
        if not score:
            continue
        (best, top), total = score.most_common(1)[0], sum(score.values())
        if seen and seen.most_common(1)[0][0] == best:
            out[bus] = [DEPOTS[best][0], 1]            # seen at that depot
        elif total >= 2 and top / total >= 0.6:
            out[bus] = [DEPOTS[best][0], 0]            # best guess from where it starts and finishes
        elif total >= 1:
            leaning[bus] = (DEPOTS[best][0], top / total)  # some evidence, not enough to call it yet
    for bus, name in read_json(DEPOT_MANUAL, {}).items():
        if not str(bus).startswith("_") and isinstance(name, str) and name.strip():
            out[str(bus)] = [name.strip(), 2]          # confirmed by hand

    # Rolling memory so every bus gets an answer, best evidence first:
    #  2 confirmed by hand · 1 seen at depot · 0 start/finish pattern (last 3 weeks)
    # -2 worked out on an earlier day (memory, never forgotten) · -1 likely, from the routes it runs today
    memory = read_json(DEPOT_MEMORY, {})
    for bus, (name, lvl) in out.items():
        m = memory.get(bus)
        if m and m.get("lvl", -1) >= 0 and lvl >= 0 and m["d"] != name:
            log_change(f"bus-{bus}-{name}", "depot", f"Bus {bus} now looks to run from {name} (was {m['d']})")
        memory[bus] = {"d": name, "lvl": lvl, "on": today}
    routes_today = defaultdict(Counter)                  # bus -> routes it ran today
    for bus, ts in per_bus.items():
        for tid, _ in ts:
            routes_today[bus][pats[tix[tid]][0]] += 1
    rd = read_json(ROUTE_DEPOTS, {})
    for bus, rs in routes_today.items():                 # learn which depot runs each route, from sure buses only
        if bus in out and out[bus][1] >= 0:
            for r in rs:
                day = rd.setdefault(r, {}).setdefault(today, {})
                day[out[bus][0]] = day.get(out[bus][0], 0) + 1
    for r in list(rd):
        rd[r] = {d: v for d, v in rd[r].items() if d > cutoff}
        if not rd[r]:
            del rd[r]
    week = iso(now_syd().date() - dt.timedelta(days=7))
    for r, days in rd.items():   # a route whose depot has switched: last 7 days vs the 2 weeks before
        recent, earlier = Counter(), Counter()
        for d, v in days.items():
            (recent if d > week else earlier).update(v)
        if sum(recent.values()) >= 5 and sum(earlier.values()) >= 5:
            a, b = recent.most_common(1)[0], earlier.most_common(1)[0]
            if a[0] != b[0] and a[1] / sum(recent.values()) >= 0.7:
                log_change(f"route-{r}-{a[0]}", "depot", f"Route {r} now mostly run from {a[0]} depot (was {b[0]})")
    route_share = {}
    for r, days in rd.items():
        c = Counter()
        for v in days.values():
            c.update(v)
        route_share[r] = {k: n / sum(c.values()) for k, n in c.items()}
    for bus in set(per_bus) | set(memory) | set(leaning):
        if bus in out:
            continue
        m = memory.get(bus)
        guess = Counter()
        for r, n in routes_today.get(bus, {}).items():
            for d, share in route_share.get(r, {}).items():
                guess[d] += share * n
        if bus in leaning:
            guess[leaning[bus][0]] += 2 * leaning[bus][1]
        if m and m.get("lvl", -1) >= 0:                  # placed with real evidence on an earlier day
            stale = m.get("on", "") < iso(now_syd().date() - dt.timedelta(days=60))
            total = sum(guess.values())
            if not (stale and total >= 3 and guess.most_common(1)[0][0] != m["d"]
                    and guess.most_common(1)[0][1] / total >= 0.8):
                out[bus] = [m["d"], -2, m["on"]]         # memory wins unless it's old and today clearly disagrees
                continue
        if guess:
            out[bus] = [guess.most_common(1)[0][0], -1]
            memory[bus] = {"d": out[bus][0], "lvl": -1, "on": today}
        elif m:                                          # only ever a route guess, and nothing new today
            out[bus] = [m["d"], -2, m["on"]]
    write_json(DEPOT_VOTES, votes)
    write_json(DEPOT_MEMORY, memory)
    write_json(ROUTE_DEPOTS, rd)
    write_json(DEPOT_FILE, {"updated": now_syd().isoformat(timespec="seconds"), "buses": out})


HOME_TRIPS = {}
FEED_ODD = {"added": set(), "unknown": set()}   # Keolis trip updates marked ADDED, or with a trip id not in our timetable
FEED_CHECKS = os.path.join(HIST, "feed_checks.csv")   # daily counts of those, to check cancellations aren't replaced trips


def record_feed_checks():
    """Audit log: if Keolis often swaps a cancelled trip for an added one, or our timetable copy is out of
    date, these counts show it. Adds no figure to the site."""
    by_date = defaultdict(lambda: {"added": set(), "unknown": set()})
    for kind in ("added", "unknown"):
        for d, tid in FEED_ODD[kind]:
            by_date[d][kind].add(tid)
    rows = []
    for d, kinds in by_date.items():
        st = load_state(d)
        fc = st.setdefault("feed_checks", {"added": [], "unknown": []})
        for kind in ("added", "unknown"):
            fc[kind] = sorted(set(fc.get(kind, [])) | kinds[kind])
        save_state(d, st)
        rows.append({"date": d, "added_trips": len(fc["added"]), "unknown_trips": len(fc["unknown"])})
    if rows:
        upsert_csv(FEED_CHECKS, ["date", "added_trips", "unknown_trips"], rows, ["date"], keep_max=("added_trips", "unknown_trips"))


def planned_map(op):
    """{(service_date, trip_id): reason} of planned cancellations for op ("KD" Keolis, "CDC")."""
    if op not in _PLANNED:
        _PLANNED[op] = {(r["service_date"], r["trip_id"]): r["reason"] for r in read_csv(PLANNED_LOG)
                        if r.get("op") == op and r["service_date"] >= PLANNED_FROM}
    return _PLANNED[op]


def split_planned(rows, op):
    """(counted, planned) cancellation rows."""
    pm = planned_map(op)
    keep, plan = [], []
    for r in rows:
        reason = pm.get((r["service_date"], r["trip_id"]))
        (plan if reason else keep).append({**r, "planned": reason} if reason else r)
    return keep, plan


def tag_planned(hdr, home, cross, cxl_rows):
    """Read TfNSW's service alerts and log any Keolis or CDC cancellation a planned alert covers
    (data/planned.csv, the audit trail). Writes data/alerts.json. Never raises."""
    ours = set(home.get("routes", {})) | set((cross or {}).get("nb_routes", []))
    ours_trips = set(home.get("trips", {})) | set((cross or {}).get("trips", {}))
    try:
        r = requests.get(planned.ALERTS_URL, headers=hdr, timeout=120)
        r.raise_for_status()
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(r.content)
        alerts = planned.parse_alerts(feed, gtfs_realtime_pb2.Alert)
        status = f"ok ({len(feed.entity)} alerts read)"
    except Exception as exc:
        alerts, status = [], f"alerts feed unavailable: {str(exc)[:160]}"
        print(status)
    alerts = [a for a in alerts if set(a["routes"]) & ours or set(a["trips"]) & ours_trips]
    names = {**(cross or {}).get("routes", {}), **home.get("routes", {})}
    write_json(ALERTS_FILE, {"updated": now_syd().isoformat(timespec="seconds"), "status": status,
                             "alerts": [{"reason": a["reason"], "header": a["header"], "cause": a["cause"], "effect": a["effect"],
                                         "routes": sorted({names.get(x, x) for x in a["routes"]}), "trips": len(a["trips"]),
                                         "periods": a["periods"]} for a in alerts if a["reason"]]})
    if not any(a["reason"] for a in alerts):
        return
    since = max(PLANNED_FROM, iso(now_syd().date() - dt.timedelta(days=1)))
    have = {(r["op"], r["service_date"], r["trip_id"]) for r in read_csv(PLANNED_LOG)}
    stamp = now_syd().isoformat(timespec="seconds")
    new = []
    for op, rows, trips in (("KD", cxl_rows, home["trips"]), ("CDC", read_csv(CDC_CXL_LOG) if cross else [], (cross or {}).get("trips", {}))):
        for row in rows:
            if row["service_date"] < since or row.get("reinstated") or (op, row["service_date"], row["trip_id"]) in have:
                continue
            a = planned.match(row, (trips.get(row["trip_id"]) or [""])[0], alerts)
            if a:
                new.append({"service_date": row["service_date"], "op": op, "trip_id": row["trip_id"], "route": row["route"],
                            "start_time": row["start_time"], "reason": a["reason"], "alert": a["header"][:120], "tagged_at": stamp})
    if new:
        write_csv(PLANNED_LOG, PLANNED_FIELDS, read_csv(PLANNED_LOG) + new)
        _PLANNED.clear()
        print(f"Planned cancellations tagged: {len(new)}")


def read_feed(hdr, prefix_to_code, home, school_routes, cross=None):
    r = requests.get(f"{API}/realtime/buses", headers=hdr, timeout=120)
    r.raise_for_status()
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(r.content)
    CANCELED = gtfs_realtime_pb2.TripDescriptor.CANCELED
    today = now_syd().strftime("%Y%m%d")
    home_trips, home_routes = home["trips"], home["routes"]
    cross_routes = (cross or {}).get("routes", {})
    cross_trips = (cross or {}).get("trips", {})
    seen = []
    for e in feed.entity:
        if not e.HasField("trip_update"):
            continue
        tu = e.trip_update
        td = tu.trip
        info = home_trips.get(td.trip_id)
        rid = td.route_id or (info[0] if info else "")
        if rid and rid in cross_routes and rid not in home_routes:
            info = cross_trips.get(td.trip_id)
            code = CROSS_CODE
        else:
            prefix = rid.split("_")[0] if "_" in rid else ""
            code = HOME_CODE if (info or rid in home_routes) else prefix_to_code.get(prefix, f"agency:{prefix}" if prefix else "")
        if not code:
            continue
        static_start = info[2] if info else ""
        sdate = service_date(td.start_date, td.start_time, static_start, today).replace("-", "")
        if code == HOME_CODE and td.trip_id:   # audit: trips the timetable doesn't know, or added on the day
            ADDED = gtfs_realtime_pb2.TripDescriptor.ADDED
            if td.schedule_relationship == ADDED:
                FEED_ODD["added"].add((f"{sdate[:4]}-{sdate[4:6]}-{sdate[6:8]}", td.trip_id))
            if not info:
                FEED_ODD["unknown"].add((f"{sdate[:4]}-{sdate[4:6]}-{sdate[6:8]}", td.trip_id))
        seen.append({
            "code": code,
            "date": f"{sdate[:4]}-{sdate[4:6]}-{sdate[6:8]}",
            "trip_id": td.trip_id,
            "route_id": rid,
            "cancelled": td.schedule_relationship == CANCELED,
            "school": rid in school_routes,
            "delay": trip_delay(tu),
            "start_delay": trip_start_delay(tu),
            "start_time": (static_start or td.start_time)[:5],
        })
    return seen


# ---------------------------------------------------------------- state
def load_state(date):
    # "created" says when this day's record was started: one started after 00:30 means the working cache
    # was lost mid-day, so its counts are partial (see full_day_state).
    return read_json(os.path.join(STATE_DIR, f"{date}.json"),
                     {"regions": {}, "created": now_syd().isoformat(timespec="seconds")})


def full_day_state(date, state):
    """True if this day's record was started by 00:30 that day (so no counts were lost)."""
    return state.get("created", "9")[:16] <= f"{date}T00:30"


def save_state(date, state):
    write_json(os.path.join(STATE_DIR, f"{date}.json"), state)


def prune_state(keep):
    if not os.path.isdir(STATE_DIR):
        return
    for f in os.listdir(STATE_DIR):
        if f.endswith(".json") and f[:-5] not in keep:
            os.remove(os.path.join(STATE_DIR, f))


def apply_observations(seen):
    """Merge this run into per-day state. Returns new home cancellations."""
    by_date = defaultdict(list)
    for s in seen:
        by_date[s["date"]].append(s)
    touched = {}
    for date, items in by_date.items():
        st = load_state(date)
        for s in items:
            if s["school"]:
                continue
            reg = st["regions"].setdefault(s["code"], {"cxl": [], "delay": {}})
            start = reg.setdefault("start", {})
            if s["cancelled"]:
                if s["trip_id"] not in reg["cxl"]:
                    reg["cxl"].append(s["trip_id"])
                reg["delay"].pop(s["trip_id"], None)
                start.pop(s["trip_id"], None)
            elif s["trip_id"] in reg["cxl"] and (s["delay"] is not None or s["start_delay"] is not None):
                # Marked cancelled earlier, now running after all: it was reinstated, so stop counting it
                # (the Keolis log already did this; other regions now do too, so the regions table is fair).
                reg["cxl"].remove(s["trip_id"])
                reg.setdefault("reinstated", []).append(s["trip_id"])
            if not s["cancelled"] and s["trip_id"] not in reg["cxl"]:
                if s["delay"] is not None and s["delay"] > MAX_PLAUSIBLE_DELAY:
                    s["delay"] = None
                if s["start_delay"] is not None and s["start_delay"] > MAX_PLAUSIBLE_DELAY:
                    s["start_delay"] = None
                if s["delay"] is not None:
                    prev = reg["delay"].get(s["trip_id"])
                    reg["delay"][s["trip_id"]] = s["delay"] if prev is None else max(prev, s["delay"])
                if s["start_delay"] is not None:
                    start[s["trip_id"]] = s["start_delay"]  # latest reading is closest to actual departure
        save_state(date, st)
        touched[date] = st
    return touched


# ---------------------------------------------------------------- home region analysis
def home_scheduled(home, date):
    """List of (trip_id, route_id, headsign, start_min) scheduled on date."""
    out = []
    services = home.get("services", {})
    school = set(home.get("school_routes", []))
    for tid, info in home["trips"].items():
        rid, hs, start, sid = info[:4]
        if rid not in school and date in services.get(sid, ()):
            out.append((tid, rid, hs, hhmm_to_min(start)))
    return out


TIME_BANDS = [("before 6am", 0, 6), ("6–9am", 6, 9), ("9am–4pm", 9, 16), ("4–7pm", 16, 19), ("after 7pm", 19, 48)]


def time_band(m):
    """Index into TIME_BANDS for a trip starting at minute m (after-midnight trips count as after 7pm)."""
    if m is None:
        return None
    h = m // 60
    if h >= 24:
        return 4
    return next(i for i, (_, a, b) in enumerate(TIME_BANDS) if a <= h < b)


def find_gaps(sched, cancelled, routes, trip_info=None):
    """Longest waits created by cancellations, per route + starting stop.

    From 7 Dec 2026 (GAPS_BY_STOP_FROM) trips are grouped by route and first stop, so any bus on the same
    route leaving the same stop counts as "the next bus", whatever its destination (e.g. a 155 to Mona Vale
    fills a gap in 155s to Bayview Gardens). Falls back to route + destination when the first stop is unknown.
    """
    trip_info = trip_info or {}
    hs_of = {}
    groups = defaultdict(list)
    for tid, rid, hs, m in sched:
        if m is not None:
            info = trip_info.get(tid) or []
            stop = info[4] if len(info) > 4 and info[4] else None
            hs_of[tid] = hs
            groups[(rid, ("stop", stop) if stop else ("hs", hs))].append((m, tid))
    gaps = []
    for (rid, _key), trips in groups.items():
        trips.sort()
        if len(trips) < 2:
            continue
        diffs = [b[0] - a[0] for a, b in zip(trips, trips[1:]) if b[0] > a[0]]
        normal = statistics.median(diffs) if diffs else None
        i = 0
        while i < len(trips):
            if trips[i][1] in cancelled:
                j = i
                while j < len(trips) and trips[j][1] in cancelled:
                    j += 1
                prev_run = trips[i - 1][0] if i > 0 else None
                next_run = trips[j][0] if j < len(trips) else None
                n = j - i
                hs = hs_of.get(trips[i][1], "")
                # A cancelled trip next to a timetable break (e.g. last AM-peak-only trip before the PM run)
                # doesn't create a real wait of hours: report it like "end of service" instead of a huge gap.
                block = [t[0] for t in trips[max(i - 1, 0):j + 1]]
                longest_sched = max((b - a for a, b in zip(block, block[1:])), default=0)
                # From 11 Dec 2026 a scheduled gap of over 3 hours is always a break, whatever the median: on
                # stops with only a few trips a day the median itself is huge (263 from Amherst St: 7:01, 8:05,
                # 6:23pm gave a median of 341 min, so a cancelled 8:05 showed as a 682 min "wait").
                brk = bool(longest_sched > 180 or (normal and longest_sched > max(3 * normal, 90)))
                if brk:
                    next_run = None
                if prev_run is not None and next_run is not None:
                    gap = next_run - prev_run
                    # "Normally": the timetable's own gap at that time of day (longest scheduled gap across the
                    # cancelled run), not the all-day median, which overstated off-peak waits.
                    local = max((b - a for a, b in zip(block, block[1:]) if b > a), default=None)
                    gaps.append({"route": routes.get(rid, rid), "headsign": hs, "from": min_to_hhmm(prev_run),
                                 "to": min_to_hhmm(next_run), "gap_min": gap, "normal_min": local or normal,
                                 "cancelled_in_row": n})
                elif prev_run is not None:
                    gaps.append({"route": routes.get(rid, rid), "headsign": hs, "from": min_to_hhmm(prev_run),
                                 "to": "end of run" if brk else "end of day", "gap_min": None, "normal_min": normal,
                                 "cancelled_in_row": n})
                i = j
            else:
                i += 1
    gaps.sort(key=lambda g: (g["gap_min"] is None, -(g["gap_min"] or 0), -g["cancelled_in_row"]))
    return gaps


def home_day(home, date, cxl_rows, state):
    routes = home["routes"]
    name_to_rid = {}
    for rid, nm in routes.items():
        name_to_rid.setdefault(nm, rid)
    sched = home_scheduled(home, date)
    cutoff = hhmm_to_min(PARTIAL_DAYS.get(date, "00:00"))
    sched = [t for t in sched if t[3] is None or t[3] >= cutoff]
    cxl_all = [r for r in cxl_rows if r["service_date"] == date and not r.get("reinstated")
               and (hhmm_to_min(r["start_time"]) is None or hhmm_to_min(r["start_time"]) >= cutoff)]
    school_names = {routes.get(rid, rid) for rid in home.get("school_routes", [])}
    cxl_today = [r for r in cxl_all if r["route"] not in school_names]
    school_cxl = [r for r in cxl_all if r["route"] in school_names]
    # Planned (special event / road closure) cancellations: as if taken out of the timetable
    region_cxl_n = len(cxl_today)   # the region table keeps them: other operators can't be checked this way
    cxl_today, planned_rows = split_planned(cxl_today, "KD")
    planned_ids = {r["trip_id"] for r in planned_rows}
    sched = [t for t in sched if t[0] not in planned_ids]
    # Only count trips due to have left by now. The feed cancels some trips hours ahead; counting them
    # (and the rest of the day's timetable) early made today's figures look odd before buses had run.
    now = now_syd()
    now_m = now.hour * 60 + now.minute + 1440 * (now.date() - dt.date.fromisoformat(date)).days
    is_due = lambda m: m is None or m <= now_m
    sched_all = sched
    sched = [t for t in sched if is_due(t[3])]
    cxl_due = [r for r in cxl_today if is_due(hhmm_to_min(r["start_time"]))]
    cancelled = {r["trip_id"] for r in cxl_due}
    due_ids = {t[0] for t in sched}   # on-time/late only for trips due by now (the feed also predicts upcoming trips)
    home_state = state["regions"].get(HOME_CODE, {})
    # The trip feed gives nearly every trip a reading, even when no bus is tracked on it (a timetable-based
    # guess). From BUS_SEEN_ONTIME_FROM, only trips a bus actually reported its position on count as on time
    # or late; suspected ghost buses and untracked trips count as neither.
    if date >= BUS_SEEN_ONTIME_FROM:
        disk = load_state(date)
        seen_ids = set(disk.get("fleet", {})) | set(disk.get("seen", []))
        ok = lambda t: t in seen_ids and t not in set(disk.get("ghost_ids", []))
    else:
        ok = lambda t: True
    anywhere = {t: d for t, d in home_state.get("delay", {}).items() if t not in cancelled and t in due_ids and ok(t) and d <= MAX_PLAUSIBLE_DELAY}
    delays = {t: d for t, d in home_state.get("start", {}).items() if t not in cancelled and t in due_ids and ok(t) and d <= MAX_PLAUSIBLE_DELAY}

    def is_peak(m, rng):
        return m is not None and (m // 60) % 24 in rng

    am_s = [t for t in sched if is_peak(t[3], AM_PEAK)]
    pm_s = [t for t in sched if is_peak(t[3], PM_PEAK)]
    am_c = sum(1 for r in cxl_due if is_peak(hhmm_to_min(r["start_time"]), AM_PEAK))
    pm_c = sum(1 for r in cxl_due if is_peak(hhmm_to_min(r["start_time"]), PM_PEAK))
    gaps = find_gaps(sched_all, cancelled, routes, home["trips"] if date >= GAPS_BY_STOP_FROM else None)   # full timetable so the next bus after a gap is known
    longest = next((g for g in gaps if g["gap_min"]), None)

    # per route
    r_sched = Counter(routes.get(t[1], t[1]) for t in sched)
    r_cxl = Counter(r["route"] for r in cxl_due)
    trip_route = {t[0]: routes.get(t[1], t[1]) for t in sched_all}
    for tid, (rid, *_rest) in home["trips"].items():
        trip_route.setdefault(tid, routes.get(rid, rid))
    r_obs, r_late, r_on = Counter(), Counter(), Counter()
    for tid, d in delays.items():
        rn = trip_route.get(tid)
        if rn:
            r_obs[rn] += 1
            if d > LATE_SECONDS:
                r_late[rn] += 1
            elif d >= EARLY_SECONDS:
                r_on[rn] += 1
    route_rows = []
    for rn in sorted(set(r_sched) | set(r_cxl) | set(r_obs)):
        route_rows.append({"date": date, "route": rn, "scheduled": r_sched[rn], "cancelled": r_cxl[rn],
                           "observed": r_obs[rn], "late": r_late[rn], "ontime": r_on[rn]})

    # From 11 Dec 2026 lateness is only published grouped by route and time of day, never as single runs
    # (a single run can point to its regular driver). A group shows only with 3+ tracked trips and 2+ late.
    grp = defaultdict(lambda: [0, 0, 0])   # tracked, late, minutes late (late trips only)
    for tid, d in anywhere.items():
        info = home["trips"].get(tid)
        band = time_band(hhmm_to_min(info[2]) if info else None)
        if band is None:
            continue
        g = grp[(trip_route.get(tid, "?"), band)]
        g[0] += 1
        if d > LATE_SECONDS:
            g[1] += 1
            g[2] += d / 60
    late_trips = sorted(({"route": rn, "band": TIME_BANDS[b][0], "band_order": b, "tracked": g[0], "late": g[1],
                          "avg_late_min": round(g[2] / g[1])}
                         for (rn, b), g in grp.items() if g[0] >= 3 and g[1] >= 2),
                        key=lambda x: (-x["late"] / x["tracked"], -x["avg_late_min"]))[:15]

    def peak_late(rng):
        obs = [d for t, d in delays.items() if is_peak(hhmm_to_min((home["trips"].get(t) or ["", "", ""])[2]), rng)]
        return len(obs), sum(1 for d in obs if d > LATE_SECONDS)

    am_o, am_l = peak_late(AM_PEAK)
    pm_o, pm_l = peak_late(PM_PEAK)
    late_minutes = round(sum(d for d in delays.values() if d > LATE_SECONDS) / 60)

    daily = {"date": date, "scheduled": len(sched), "cancelled": len(cancelled),
             "observed": len(delays), "late": sum(1 for d in delays.values() if d > LATE_SECONDS),
             "am_scheduled": len(am_s), "am_cancelled": am_c, "pm_scheduled": len(pm_s), "pm_cancelled": pm_c,
             "longest_gap_min": longest["gap_min"] if longest else "",
             "longest_gap_route": f'{longest["route"]} to {longest["headsign"]}' if longest else "",
             "am_observed": am_o, "am_late": am_l, "pm_observed": pm_o, "pm_late": pm_l, "late_minutes": late_minutes,
             "ontime": sum(1 for d in delays.values() if EARLY_SECONDS <= d <= LATE_SECONDS),
             "anywhere_observed": len(anywhere), "anywhere_late": sum(1 for d in anywhere.values() if d > LATE_SECONDS)}
    daily["_cxl_all"] = len(cxl_today)
    daily["_cxl_region"] = region_cxl_n
    daily["_planned"] = planned_rows
    # Last 60 minutes, for the live status dial on the site.
    in_hour = lambda m: m is not None and now_m - 60 < m <= now_m
    h_sched = {t[0] for t in sched if in_hour(t[3])}
    h_cxl = sum(1 for r in cxl_today if in_hour(hhmm_to_min(r["start_time"])))
    h_delays = [d for t, d in delays.items() if t in h_sched]
    daily["_hour"] = {"scheduled": len(h_sched), "cancelled": h_cxl, "observed": len(h_delays),
                      "ontime": sum(1 for d in h_delays if EARLY_SECONDS <= d <= LATE_SECONDS),
                      "late": sum(1 for d in h_delays if d > LATE_SECONDS)}
    return daily, route_rows, gaps[:12], late_trips, cxl_today, school_cxl


def region_rows(regions, date, state):
    rows = []
    codes = set(regions) | set(state["regions"])
    for code in sorted(codes):
        reg = regions.get(code, {})
        st = state["regions"].get(code, {"cxl": [], "delay": {}})
        delays = st.get("start", {})
        sched = reg.get("scheduled_by_date", {}).get(date, 0)
        if not sched and not st.get("cxl") and not st.get("delay"):
            continue
        rows.append({"date": date, "code": code,
                     "name": reg.get("name") or (code.replace("agency:", "Operator ") if code.startswith("agency:") else code),
                     "scheduled": sched, "cancelled": len(st.get("cxl", [])), "observed": len(delays),
                     "late": sum(1 for d in delays.values() if d > LATE_SECONDS),
                     "ontime": sum(1 for d in delays.values() if EARLY_SECONDS <= d <= LATE_SECONDS)})
    return rows


# ---------------------------------------------------------------- outputs
def pct(a, b):
    return round(100 * a / b, 1) if b else None


def sum_rows(rows, fields):
    return {f: sum(int(r.get(f) or 0) for r in rows) for f in fields}


SCHOOL_ROUTE_NAMES_CACHE = set()


def build_outputs(today, live_extra, status):
    school_names = set(SCHOOL_ROUTE_NAMES_CACHE)
    r8 = [r for r in read_csv(R8_DAILY) if r["date"] <= iso(today)]   # never a future (all-zero) day
    routes_hist = [r for r in read_csv(R8_ROUTES) if r["route"] not in school_names and not SCHOOL_NAME.match(r["route"])]
    routes_hist = [r for r in routes_hist if r["date"] <= iso(today)]
    regions_hist = [r for r in read_csv(REGIONS_DAILY) if r["date"] <= iso(today)]
    cxl = [r for r in read_csv(CXL_LOG) if r["route"] not in school_names and not SCHOOL_NAME.match(r["route"])
           and not r.get("reinstated")]
    cxl = split_planned(cxl, "KD")[0]
    tstr = iso(today)

    def window(rows, days):
        start = iso(today - dt.timedelta(days=days - 1))
        return [r for r in rows if start <= r["date"] <= tstr]

    F = ["scheduled", "cancelled", "observed", "late", "am_scheduled", "am_cancelled", "pm_scheduled", "pm_cancelled",
         "am_observed", "am_late", "pm_observed", "pm_late", "late_minutes",
         "ontime", "anywhere_observed", "anywhere_late"]
    totals = {k: sum_rows(window(r8, n) if n else r8, F) for k, n in (("7", 7), ("30", 30), ("all", 0))}
    for t in totals.values():
        t["cancel_pct"] = pct(t["cancelled"], t["scheduled"])
        t["late_pct"] = pct(t["late"], t["observed"])
        t["am_pct"] = pct(t["am_cancelled"], t["am_scheduled"])
        t["pm_pct"] = pct(t["pm_cancelled"], t["pm_scheduled"])
        off_s = t["scheduled"] - t["am_scheduled"] - t["pm_scheduled"]
        off_c = t["cancelled"] - t["am_cancelled"] - t["pm_cancelled"]
        t["off_pct"] = pct(off_c, off_s)
        t["am_late_pct"] = pct(t["am_late"], t["am_observed"])
        t["pm_late_pct"] = pct(t["pm_late"], t["pm_observed"])
        t["off_late_pct"] = pct(t["late"] - t["am_late"] - t["pm_late"], t["observed"] - t["am_observed"] - t["pm_observed"])
        t["avg_late_min"] = round(t["late_minutes"] / t["late"], 1) if t["late"] else None
        t["ontime_pct"] = pct(t["ontime"], t["observed"])
        t["anywhere_late_pct"] = pct(t["anywhere_late"], t["anywhere_observed"])

    # league table (30 days)
    agg = defaultdict(lambda: Counter())
    for r in window(routes_hist, 30):
        if r["date"] in PARTIAL_DAYS:   # part days left out of the league (from 11 Dec 2026)
            continue
        for f in ("scheduled", "cancelled", "observed", "late", "ontime"):
            agg[r["route"]][f] += int(r[f] or 0)
    league = []
    for rn, c in agg.items():
        if c["scheduled"] >= 50:
            league.append({"route": rn, **c, "cancel_pct": pct(c["cancelled"], c["scheduled"]),
                           "late_pct": pct(c["late"], c["observed"])})
    league_late = sorted([dict(route=rn, **c, late_pct=pct(c["late"], c["observed"]), cancel_pct=pct(c["cancelled"], c["scheduled"]))
                          for rn, c in agg.items() if c["observed"] >= 30],
                         key=lambda x: (-(x["late_pct"] or 0), -x["late"]))
    league.sort(key=lambda x: (-(x["cancel_pct"] or 0), -x["cancelled"]))

    # by hour / weekday (cancellations)
    hours = [0] * 24
    for r in cxl:
        m = hhmm_to_min(r["start_time"])
        if m is not None:
            hours[(m // 60) % 24] += 1
    wd_sum, wd_days = [0] * 7, [0] * 7
    for r in r8:
        if r["date"] == tstr or r["date"] in PARTIAL_DAYS:   # part days would drag the average down
            continue
        w = dt.date.fromisoformat(r["date"]).weekday()
        wd_sum[w] += int(r["cancelled"] or 0)
        wd_days[w] += 1

    # month by month (28 Dec 2026): calendar months, finished days only, part-tracked days left out (as the league does)
    mon, mroute = {}, defaultdict(lambda: defaultdict(Counter))
    for r in r8:
        if r["date"] in PARTIAL_DAYS or r["date"] == tstr:   # finished days only
            continue
        m = mon.setdefault(r["date"][:7], {"days": 0, "first": r["date"], "last": r["date"],
                                           **{f: 0 for f in ("scheduled", "cancelled", "observed", "late", "ontime")}})
        m["days"] += 1
        m["first"], m["last"] = min(m["first"], r["date"]), max(m["last"], r["date"])
        for f in ("scheduled", "cancelled", "observed", "late", "ontime"):
            m[f] += int(r.get(f) or 0)
    for r in routes_hist:
        if r["date"] not in PARTIAL_DAYS and r["date"] != tstr:
            for f in ("scheduled", "cancelled"):
                mroute[r["date"][:7]][r["route"]][f] += int(r[f] or 0)
    monthly = []
    for k in sorted(mon):
        m = mon[k]
        cand = [(pct(c["cancelled"], c["scheduled"]), c["cancelled"], rn) for rn, c in mroute[k].items() if c["scheduled"] >= 50]
        w = max(cand) if cand else None
        monthly.append({"month": k, **m, "so_far": k == tstr[:7],
                        "cancel_pct": pct(m["cancelled"], m["scheduled"]), "ontime_pct": pct(m["ontime"], m["observed"]),
                        "late_pct": pct(m["late"], m["observed"]),
                        "worst_route": w[2] if w else None, "worst_pct": w[0] if w else None, "worst_cancelled": w[1] if w else None})

    summary = {
        "updated": now_syd().isoformat(timespec="seconds"),
        "first_date": r8[0]["date"] if r8 else tstr,
        "days_tracked": len(r8),
        "daily": [{"date": r["date"], **{k: int(r.get(k) or 0) for k in ("scheduled", "cancelled", "observed", "late", "ontime", "longest_gap_min")}} for r in r8],
        "totals": totals,
        "league": league[:15],
        "league_late": league_late[:15],
        "by_hour": hours,
        "by_weekday_avg": [round(s / d, 1) if d else None for s, d in zip(wd_sum, wd_days)],
        "monthly": monthly,
    }
    write_json(os.path.join(DATA, "summary.json"), summary)

    # routes detail
    by_route = defaultdict(list)
    for r in routes_hist:
        by_route[r["route"]].append(r)
    recent_cxl = defaultdict(list)
    for r in sorted(cxl, key=lambda r: (r["service_date"], r["start_time"]), reverse=True):
        if len(recent_cxl[r["route"]]) < 25:
            recent_cxl[r["route"]].append([r["service_date"], r["start_time"], r["headsign"]])
    routes_out = {}
    for rn, rows in by_route.items():
        rows.sort(key=lambda r: r["date"])
        t30 = sum_rows(window(rows, 30), ("scheduled", "cancelled", "observed", "late", "ontime"))
        tall = sum_rows(rows, ("scheduled", "cancelled", "observed", "late", "ontime"))
        routes_out[rn] = {
            "d30": {**t30, "cancel_pct": pct(t30["cancelled"], t30["scheduled"]), "late_pct": pct(t30["late"], t30["observed"]), "ontime_pct": pct(t30["ontime"], t30["observed"])},
            "all": {**tall, "cancel_pct": pct(tall["cancelled"], tall["scheduled"]), "late_pct": pct(tall["late"], tall["observed"])},
            # every day since tracking began (was the last 90 until 28 Dec 2026)
            "daily": [[r["date"], int(r["scheduled"] or 0), int(r["cancelled"] or 0), int(r["observed"] or 0), int(r["late"] or 0)] for r in rows],
            "recent": recent_cxl.get(rn, []),
        }
    write_json(os.path.join(DATA, "routes.json"), routes_out)

    # regions comparison
    def reg_table(rows):
        agg = {}
        for r in rows:
            a = agg.setdefault(r["code"], {"code": r["code"], "name": r["name"], "scheduled": 0, "cancelled": 0, "observed": 0, "late": 0, "ontime": 0})
            a["name"] = r["name"] or a["name"]
            for f in ("scheduled", "cancelled", "observed", "late", "ontime"):
                a[f] += int(r[f] or 0)
        out = []
        for a in agg.values():
            if not a["scheduled"]:
                continue  # can't give a fair rate without the timetable
            a["cancel_pct"] = pct(a["cancelled"], a["scheduled"])
            a["late_pct"] = pct(a["late"], a["observed"])
            a["ontime_pct"] = pct(a["ontime"], a["observed"])
            a["home"] = a["code"] == HOME_CODE
            out.append(a)
        out.sort(key=lambda a: -(a["cancel_pct"] or 0))
        return out

    regions_out = {
        "today": reg_table([r for r in regions_hist if r["date"] == tstr]),
        # part days left out of the 7- and 30-day tables (from 11 Dec 2026)
        "d7": reg_table([r for r in window(regions_hist, 7) if r["date"] not in PARTIAL_DAYS]),
        "d30": reg_table([r for r in window(regions_hist, 30) if r["date"] not in PARTIAL_DAYS]),
    }
    write_json(os.path.join(DATA, "regions.json"), regions_out)

    live_extra = dict(live_extra or {})
    departed = live_extra.pop("departed", None)
    ghosts_old = live_extra.pop("ghosts_old", [])
    if departed is not None:   # own file: old trips rarely change, so the site fetches it every 15 min only
        write_json(os.path.join(DATA, "departed.json"), {"updated": summary["updated"], "date": tstr, "trips": departed,
                                                         "ghosts": ghosts_old})
    live = {"updated": summary["updated"], "status": status, "date": tstr, **live_extra}
    write_json(os.path.join(DATA, "live.json"), live, pretty=True)


# ---------------------------------------------------------------- main
# ---------------------------------------------------------------- My Bus data
def write_timetable(home, today, cross=None):
    """Today's regular (non-school) trips by route, written once a day. CDC routes through the
    Northern Beaches are added as 'route (CDC)', with trip ids prefixed 'c:'."""
    old = read_json(TIMETABLE, {})
    if old.get("date") == today and (old.get("cdc") or not cross):
        return
    by_route = defaultdict(list)
    for tid, rid, hs, m in home_scheduled(home, today):
        info = home["trips"][tid]
        by_route[home["routes"].get(rid, rid)].append([tid, info[2], hs, info[4] if len(info) > 4 else ""])
    if cross:
        for tid, rid, hs, m in cross_scheduled(cross, today):
            info = cross["trips"][tid]
            by_route[cross["routes"].get(rid, rid) + " (CDC)"].append(["c:" + tid, info[2], hs, info[4] if len(info) > 4 else ""])
    for v in by_route.values():
        v.sort(key=lambda t: t[1])
    write_json(TIMETABLE, {"date": today, "cdc": bool(cross), "routes": dict(sorted(by_route.items()))})


def record_occupancy(occ):
    """Keep the fullest level seen for each trip, per day."""
    by_date = defaultdict(dict)
    for (d, tid), level in occ.items():
        by_date[d][tid] = level
    for d, levels in by_date.items():
        st = load_state(d)
        reg = st["regions"].setdefault(HOME_CODE, {"cxl": [], "delay": {}})
        o = reg.setdefault("occ", {})
        for tid, level in levels.items():
            o[tid] = max(level, o.get(tid, 0))
        save_state(d, st)


def planned_live(rows):
    """Live-file fields for today's planned cancellations (shown separately, not counted)."""
    now_m = now_syd().hour * 60 + now_syd().minute
    return {"planned_trips": [{k: r[k] for k in ("start_time", "route", "headsign", "trip_id")} | {"reason": r["planned"]}
                              for r in sorted(rows, key=lambda r: r["start_time"] or "99")],
            "planned_due": sum(1 for r in rows if (hhmm_to_min(r["start_time"]) or 0) <= now_m),
            "planned_reasons": [k for k, _ in Counter(r["planned"] for r in rows).most_common(3)]}


def live_active(home, today, state, occ_now, cross=None):
    """Status of trips that started in the last 3 hours or start in the next hour."""
    now_m = now_syd().hour * 60 + now_syd().minute
    out = {}
    jobs = [(HOME_CODE, "", home_scheduled(home, today))]
    if cross:
        jobs.append((CROSS_CODE, "c:", cross_scheduled(cross, today)))
    for code, pre, sched in jobs:
        reg = state["regions"].get(code, {})
        start, anywhere = reg.get("start", {}), reg.get("delay", {})
        out.update(_active(sched, start, anywhere, occ_now, today, now_m, pre))
    return out


def live_departed(home, today, state, cross=None):
    """Trips that left more than 3 hours ago (too old for live_active), with their saved delays,
    so the site can still show "Left on time" / "Left X min late" for the rest of the day."""
    now_m = now_syd().hour * 60 + now_syd().minute
    out = {}
    jobs = [(HOME_CODE, "", home_scheduled(home, today))]
    if cross:
        jobs.append((CROSS_CODE, "c:", cross_scheduled(cross, today)))
    for code, pre, sched in jobs:
        reg = state["regions"].get(code, {})
        start, anywhere = reg.get("start", {}), reg.get("delay", {})
        for tid, rid, hs, m in sched:
            if m is None or m >= now_m - 180:
                continue
            s, a = start.get(tid), anywhere.get(tid)
            s = None if s is not None and s > MAX_PLAUSIBLE_DELAY else s
            a = None if a is not None and a > MAX_PLAUSIBLE_DELAY else a
            if s is None and a is None:
                continue
            out[pre + tid] = [None if s is None else round(s / 60), None if a is None else round(a / 60)]
    return out


def _active(sched, start, anywhere, occ_now, today, now_m, pre):
    out = {}
    for tid, rid, hs, m in sched:
        if m is None or not (now_m - 180 <= m <= now_m + 60):
            continue
        s, a, o = start.get(tid), anywhere.get(tid), occ_now.get((today, tid))
        s = None if s is not None and s > MAX_PLAUSIBLE_DELAY else s
        a = None if a is not None and a > MAX_PLAUSIBLE_DELAY else a
        if s is None and a is None and o is None:
            continue
        out[pre + tid] = [None if s is None else round(s / 60), None if a is None else round(a / 60), None if pre else o]
    return out


def record_ghosts(home, cross, today, seen, cxl_rows):
    """Ghost buses: trips due GHOST_AFTER_MIN+ minutes ago that aren't cancelled, but no bus has reported
    its position on them. The trip-updates feed still gives these a timetable-based "on time" reading, so
    without this they look like they ran. Some will be real buses with a broken tracker, so the site calls
    them "No GPS seen". Only judged while the vehicle feed is working: every run that reads it OK is noted
    (state["vehreads"], minutes of the day), and a trip needs 2+ good reads since its departure.
    Returns fields for live.json."""
    st = load_state(today)
    now = now_syd()
    now_m = now.hour * 60 + now.minute
    reads = st.setdefault("vehreads", [])
    fleet = st.get("fleet", {})
    # A good read = the vehicle feed worked and showed our buses. Overnight the few buses out are on
    # yesterday's 24:xx trips (not in today's fleet), so then one Keolis bus in this snapshot is enough.
    on_road = sum(1 for _, t in VEHICLES if not t.startswith("c:"))
    if VEH_FEED["ok"] and (len([k for k in fleet if not k.startswith("c:")]) >= 5
                           or (now.hour < NIGHT_GHOST_UNTIL_H and on_road >= 1)):
        if not reads or reads[-1] != now_m:
            reads.append(now_m)
        save_state(today, st)
    if not reads or now_m - reads[-1] > 12:   # vehicle feed not working right now: don't guess
        return {"ghosts": [], "ghost_status": "paused: vehicle feed not available"}
    try:   # note replacement runs (first time seen) in each service day's record
        for (d, tid), (base, label, ts) in REPLACEMENTS.items():
            dst = st if d == today else load_state(d)
            reps = dst.setdefault("replacements", {})
            if tid not in reps and ts:
                t = dt.datetime.fromtimestamp(ts, SYD)
                fm = t.hour * 60 + t.minute + (1440 if iso(t.date()) > d else 0)
                reps[tid] = [base, label, fm]
                save_state(d, dst)
    except Exception as exc:
        print("replacement runs not noted:", exc)
    out = judge_ghost_day(home, cross, today, seen, cxl_rows, reads, fleet, now_m)
    # Just after midnight: finish judging yesterday. Its last trips (23:55 on, and the 24:xx night trips)
    # weren't 5 minutes overdue before the date changed, so without this they were never checked.
    if now_m < NIGHT_GHOST_UNTIL_H * 60:
        y = iso(dt.date.fromisoformat(today) - dt.timedelta(days=1))
        yst = load_state(y)
        if yst.get("vehreads"):
            judge_ghost_day(home, cross, y, seen, cxl_rows, yst["vehreads"] + [r + 1440 for r in reads],
                            yst.get("fleet", {}), now_m + 1440)
    return out


def day_frozen(date, today):
    """True once a past day's per-trip file is saved (from FREEZE_DAYS_FROM): its Keolis rows are then final."""
    return (FREEZE_DAYS_FROM <= date < iso(today)
            and os.path.exists(os.path.join(TRIPS_HIST, f"{date}.csv.gz")))


def apply_row_corrections():
    """Put the checked corrections in ROW_CORRECTIONS back if a collector run overwrote them."""
    files = {"r8_daily": (R8_DAILY, R8_DAILY_FIELDS), "r8_routes": (R8_ROUTES, R8_ROUTES_FIELDS),
             "regions": (REGIONS_DAILY, REGIONS_FIELDS)}
    for name, (path, fields) in files.items():
        fixes = [(k, v) for n, k, v in ROW_CORRECTIONS if n == name]
        if not fixes or not os.path.exists(path):
            continue
        rows, changed = read_csv(path), False
        for r in rows:
            for key, vals in fixes:
                if all(r.get(f) == v for f, v in key.items()):
                    for f, v in vals.items():
                        if str(r.get(f)) != v:
                            r[f] = v
                            changed = True
        if changed:
            write_csv(path, fields, rows)


def apply_ghost_corrections():
    """Put the checked corrections in GHOST_CORRECTIONS back into ghosts_daily.csv if anything undid them."""
    rows = read_csv(GHOSTS_DAILY)
    changed = False
    for r in rows:
        for f, v in GHOST_CORRECTIONS.get(r["date"], {}).items():
            if str(r.get(f)) != str(v):
                r[f] = v
                changed = True
    if changed:
        write_csv(GHOSTS_DAILY, GHOSTS_FIELDS, rows)


def replaced_ghosts(home, day, reps, bus_seen, cancelled):
    """Timetabled Keolis trips with no bus seen that a replacement run (see REPLACED_FROM) stood in for.
    Pairs are matched closest-in-time first, so one replacement clears at most one trip."""
    if not reps:
        return set()
    sched = [(tid, rid, hs, m) for tid, rid, hs, m in home_scheduled(home, day)
             if m is not None and tid not in bus_seen and tid not in cancelled]
    pairs = []
    for rtid, (base, _label, fm) in reps.items():
        info = home["trips"].get(base)
        if not info:
            continue
        for tid, rid, hs, m in sched:
            if rid == info[0] and hs == info[1] and m - REPLACE_BEFORE_MIN <= fm <= m + REPLACE_AFTER_MIN:
                pairs.append((abs(fm - m), rtid, tid))
    used, out = set(), set()
    for _, rtid, tid in sorted(pairs):
        if rtid not in used and tid not in out:
            used.add(rtid)
            out.add(tid)
    return out


def judge_ghost_day(home, cross, day, seen, cxl_rows, reads, fleet, now_m):
    """Judge one service day's trips. now_m and reads are minutes from that day's midnight (so after
    midnight they run past 1440, matching 24:xx timetable times). Saves the day's ghost list in its state
    (for the on-time figures) and its row in ghosts_daily.csv; returns fields for live.json."""
    cancelled = {r["trip_id"] for r in cxl_rows if r["service_date"] == day and not r.get("reinstated")}
    cancelled |= {r["trip_id"] for r in read_csv(CDC_CXL_LOG) if r["service_date"] == day and not r.get("reinstated")} if cross else set()
    cancelled |= {s["trip_id"] for s in seen if s["cancelled"] and s["date"] == day}

    bus_seen = set(fleet) | set(load_state(day).get("seen", []))   # any bus on the trip, with or without a fleet number
    old = []   # ghosts due more than 3 hours ago: go to departed.json so they don't show as "Left on time"
    every = []

    replaced = set()
    if day >= REPLACED_FROM:
        replaced = replaced_ghosts(home, day, load_state(day).get("replacements", {}), bus_seen, cancelled)

    def judge(sched, pre, routes):
        due = ghosts = 0
        live, by_route = [], Counter()
        for tid, rid, hs, m in sched:
            if m is None or m < reads[0] or m + GHOST_AFTER_MIN > now_m or tid in cancelled:
                continue
            if sum(1 for r in reads if m <= r <= now_m) < 2:
                continue   # the bus-position feed wasn't read often enough since departure to judge this trip
            due += 1       # trips checked: only those that could be judged, so the share isn't understated
            if pre + tid in bus_seen or (not pre and tid in replaced):
                continue
            ghosts += 1
            every.append(pre + tid)
            by_route[routes.get(rid, rid)] += 1
            if now_m - m <= 180:
                live.append(pre + tid)
            else:
                old.append(pre + tid)
        return due, ghosts, live, by_route

    due, n, live, by_route = judge(home_scheduled(home, day), "", home["routes"])
    out = {"ghosts": live, "ghost_count": n, "ghost_due": due, "ghost_routes": by_route.most_common(5),
           "ghost_since": min_to_hhmm(reads[0])}
    if cross:
        c_due, c_n, c_live, _ = judge(cross_scheduled(cross, day), "c:", cross["routes"])
        out["ghosts"] += c_live
        out["cdc_ghost_count"] = c_n
    else:
        c_due = c_n = ""
    out["ghosts_old"] = old
    st = load_state(day)   # fresh copy: other steps may have saved this day's state since it was read
    st["ghost_ids"] = sorted(t for t in every if not t.startswith("c:"))
    save_state(day, st)
    upsert_csv(GHOSTS_DAILY, GHOSTS_FIELDS, [{"date": day, "due": due, "ghosts": n, "since": out["ghost_since"],
                                              "cdc_due": c_due, "cdc_ghosts": c_n}], ["date"])
    apply_ghost_corrections()
    return out


def finalise_trips(home, cxl_rows):
    """Once a day, save yesterday's per-trip results and rebuild the 30-day reliability stats."""
    if now_syd().hour < 4:
        return
    y = iso(now_syd().date() - dt.timedelta(days=1))
    path = os.path.join(TRIPS_HIST, f"{y}.csv.gz")
    if os.path.exists(path):
        return
    st = load_state(y)
    reg = st["regions"].get(HOME_CODE, {})
    start, occ = reg.get("start", {}), reg.get("occ", {})
    ghosts = set(st.get("ghost_ids", []))
    bus_seen = set(st.get("fleet", {})) | set(st.get("seen", []))
    off = y >= BUS_SEEN_ONTIME_FROM
    cancelled = {r["trip_id"] for r in cxl_rows if r["service_date"] == y and not r.get("reinstated")}
    skip = {t for (d, t) in planned_map("KD") if d == y}   # planned (event / closure): as if not timetabled
    cutoff = hhmm_to_min(PARTIAL_DAYS.get(y, "00:00"))
    rows = []
    for tid, rid, hs, m in home_scheduled(home, y):
        if (m is not None and m < cutoff) or tid in skip:
            continue
        info = home["trips"][tid]
        rows.append({"route": home["routes"].get(rid, rid), "headsign": hs, "start": info[2],
                     "first_stop": info[4] if len(info) > 4 else "", "cancelled": int(tid in cancelled),
                     "start_delay": "" if tid in cancelled or tid not in start or (off and (tid in ghosts or tid not in bus_seen)) else start[tid],
                     "occupancy": occ.get(tid, ""), "ghost": int(tid in ghosts)})
    if not rows:
        return
    os.makedirs(TRIPS_HIST, exist_ok=True)
    with gzip.open(path, "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    build_trip_stats()


def build_trip_stats():
    files = sorted(f for f in os.listdir(TRIPS_HIST) if f.endswith(".csv.gz"))[-TRIP_STATS_DAYS:]
    slots = {}
    for fn in files:
        with gzip.open(os.path.join(TRIPS_HIST, fn), "rt", newline="") as f:
            for r in csv.DictReader(f):
                s = slots.setdefault(r["route"], {}).setdefault(r["headsign"], {}).setdefault(r["start"], [0, 0, 0, 0, 0, 0])
                s[0] += 1
                s[1] += int(r["cancelled"])
                if r["occupancy"] != "":
                    s[4] += 1
                    s[5] += int(int(r["occupancy"]) >= CROWDED)
    # From 11 Dec 2026 per-trip lateness isn't published (a timetabled trip's late record can point to its regular
    # driver): "tracked" and "late" stay as null so the positions of the other fields don't change.
    for dirs in slots.values():
        for times in dirs.values():
            for v in times.values():
                v[2] = v[3] = None
    write_json(TRIP_STATS, {"days": len(files), "from": files[0][:10] if files else None,
                            "fields": ["days", "cancelled", "tracked", "late", "occ_tracked", "crowded"], "slots": slots})


def migrate_school_exclusion(home):
    """One-off: earlier versions counted school services. Rebuild today's figures without them."""
    if not os.path.exists(CXL_LOG):
        return
    with open(CXL_LOG) as f:
        header = f.readline()
    if "school" in header:
        return
    print("Upgrading data: excluding school services")
    school_names = {home["routes"].get(r, r) for r in home.get("school_routes", [])}
    rows = read_csv(CXL_LOG)
    for r in rows:
        r["school"] = "yes" if (r["route"] in school_names or SCHOOL_NAME.match(r["route"])) else ""
    write_csv(CXL_LOG, CXL_FIELDS, rows)
    for path, fields in ((R8_DAILY, R8_DAILY_FIELDS), (R8_ROUTES, R8_ROUTES_FIELDS), (REGIONS_DAILY, REGIONS_FIELDS)):
        kept = [r for r in read_csv(path) if r["route"] not in school_names] if path == R8_ROUTES else read_csv(path)
        today = iso(now_syd().date())
        write_csv(path, fields, [r for r in kept if r["date"] != today])
    if os.path.isdir(STATE_DIR):
        for f in os.listdir(STATE_DIR):
            os.remove(os.path.join(STATE_DIR, f))


def fix_after_midnight(rows, home):
    """Move after-midnight trips that were logged under the calendar date back to their service day."""
    changed = False
    for r in rows:
        info = home["trips"].get(r["trip_id"])
        static_start = info[2] if info else ""
        if (static_start[:2].isdigit() and int(static_start[:2]) >= 24 and r["start_time"][:2].isdigit()
                and int(r["start_time"][:2]) < 4):
            d = dt.date.fromisoformat(r["service_date"]) - dt.timedelta(days=1)
            r["service_date"], r["start_time"] = iso(d), static_start[:5]
            changed = True
    return changed


def migrate_start_measure():
    """One-off: lateness used to be 'late anywhere on the route'. It is now measured leaving the
    first stop, like Transport for NSW. Clear the old lateness figures so they aren't mixed."""
    if not os.path.exists(R8_DAILY):
        return
    with open(R8_DAILY) as f:
        if "ontime" in f.readline():
            return
    print("Upgrading data: lateness now measured at the first stop")
    clear = ("observed", "late", "am_observed", "am_late", "pm_observed", "pm_late", "late_minutes")
    for path, fields in ((R8_DAILY, R8_DAILY_FIELDS), (R8_ROUTES, R8_ROUTES_FIELDS), (REGIONS_DAILY, REGIONS_FIELDS)):
        rows = read_csv(path)
        for r in rows:
            for f in clear:
                if f in r:
                    r[f] = ""
        write_csv(path, fields, rows)


# ---------------------------------------------------------------- CDC NSW routes through the Northern Beaches
def cross_scheduled(cross, date):
    nb = set(cross.get("nb_routes", []))
    services = cross.get("services", {})
    return [(tid, info[0], info[1], hhmm_to_min(info[2])) for tid, info in cross.get("trips", {}).items()
            if info[0] in nb and date in services.get(info[3], ())]


def cdc_start():
    try:
        with open(CDC_START) as f:
            return f.read().strip()
    except FileNotFoundError:
        return None


def log_cross_cancellations(cross, seen, stamp):
    """Permanent log of cancelled CDC trips on routes through the Northern Beaches."""
    nb = set(cross.get("nb_routes", []))
    rows = read_csv(CDC_CXL_LOG)
    known = {(r["service_date"], r["trip_id"]) for r in rows}
    changed = False
    for s in seen:
        if s["code"] != CROSS_CODE or s["school"] or s["route_id"] not in nb:
            continue
        key = (s["date"], s["trip_id"])
        if s["cancelled"] and key not in known:
            known.add(key)
            info = cross["trips"].get(s["trip_id"])
            rows.append({"service_date": s["date"], "trip_id": s["trip_id"],
                         "route": cross["routes"].get(s["route_id"], s["route_id"]),
                         "start_time": s["start_time"] or (info[2] if info else ""),
                         "headsign": info[1] if info else "", "first_seen": stamp, "school": "", "reinstated": ""})
            changed = True
    running = {(s["date"], s["trip_id"]) for s in seen
               if s["code"] == CROSS_CODE and not s["cancelled"] and (s["delay"] is not None or s["start_delay"] is not None)}
    for r in rows:
        if not r.get("reinstated") and (r["service_date"], r["trip_id"]) in running:
            r["reinstated"] = stamp
            changed = True
    if changed:
        write_csv(CDC_CXL_LOG, CXL_FIELDS, rows)
    return rows


def cross_day(cross, date, cxl_rows, state, start_stamp):
    routes = cross["routes"]
    sched = cross_scheduled(cross, date)
    cutoff = 0
    if start_stamp and start_stamp[:10] == date:
        cutoff = hhmm_to_min(start_stamp[11:16]) or 0
    sched = [t for t in sched if t[3] is None or t[3] >= cutoff]
    sched_ids = {t[0] for t in sched}
    cxl_all = [r for r in cxl_rows if r["service_date"] == date and not r.get("reinstated") and r["trip_id"] in sched_ids]
    cxl_all, planned_rows = split_planned(cxl_all, "CDC")   # planned: as if not timetabled (same rule as Keolis)
    planned_ids = {r["trip_id"] for r in planned_rows}
    sched = [t for t in sched if t[0] not in planned_ids]
    now = now_syd()   # only count trips due to have left by now (same rule as Keolis)
    now_m = now.hour * 60 + now.minute + 1440 * (now.date() - dt.date.fromisoformat(date)).days
    is_due = lambda m: m is None or m <= now_m
    sched_all = sched
    sched = [t for t in sched if is_due(t[3])]
    cxl = [r for r in cxl_all if is_due(hhmm_to_min(r["start_time"]))]
    cancelled = {r["trip_id"] for r in cxl}
    st = state["regions"].get(CROSS_CODE, {})
    due_ids = {t[0] for t in sched}
    delays = {t: d for t, d in st.get("start", {}).items() if t in due_ids and t not in cancelled and d <= MAX_PLAUSIBLE_DELAY}
    gaps = find_gaps(sched_all, cancelled, routes, cross["trips"] if date >= GAPS_BY_STOP_FROM else None)
    longest = next((g for g in gaps if g["gap_min"]), None)
    daily = {"date": date, "scheduled": len(sched), "cancelled": len(cancelled), "observed": len(delays),
             "late": sum(1 for d in delays.values() if d > LATE_SECONDS),
             "ontime": sum(1 for d in delays.values() if EARLY_SECONDS <= d <= LATE_SECONDS),
             "longest_gap_min": longest["gap_min"] if longest else ""}
    trip_route = {t[0]: routes.get(t[1], t[1]) for t in sched}
    r_sched = Counter(trip_route.values())
    r_cxl = Counter(r["route"] for r in cxl)
    r_obs, r_late, r_on = Counter(), Counter(), Counter()
    for tid, d in delays.items():
        rn = trip_route[tid]
        r_obs[rn] += 1
        r_late[rn] += d > LATE_SECONDS
        r_on[rn] += EARLY_SECONDS <= d <= LATE_SECONDS
    route_rows = [{"date": date, "route": rn, "scheduled": r_sched[rn], "cancelled": r_cxl[rn], "observed": r_obs[rn],
                   "late": r_late[rn], "ontime": r_on[rn]} for rn in sorted(r_sched)]
    # Last 60 minutes, for the site's status dial when the CDC switch is picked (29 Dec 2026). Same rule as Keolis.
    in_hour = lambda m: m is not None and now_m - 60 < m <= now_m
    h_sched = {t[0] for t in sched if in_hour(t[3])}
    h_delays = [d for t, d in delays.items() if t in h_sched]
    daily["_hour"] = {"scheduled": len(h_sched),
                      "cancelled": sum(1 for r in cxl if in_hour(hhmm_to_min(r["start_time"]))),
                      "observed": len(h_delays), "ontime": sum(1 for d in h_delays if EARLY_SECONDS <= d <= LATE_SECONDS),
                      "late": sum(1 for d in h_delays if d > LATE_SECONDS)}
    return daily, route_rows, gaps[:10], cxl_all, planned_rows


def build_cross_outputs(cross, today, today_detail):
    tstr = iso(today)
    rows = [r for r in read_csv(CDC_DAILY) if r["date"] <= tstr]   # never a future (all-zero) day

    def window(rs, days):
        start = iso(today - dt.timedelta(days=days - 1))
        return [r for r in rs if start <= r["date"] <= tstr]

    totals = {}
    for k, n in (("7", 7), ("30", 30)):
        t = sum_rows(window(rows, n), ("scheduled", "cancelled", "observed", "late", "ontime"))
        t.update(cancel_pct=pct(t["cancelled"], t["scheduled"]), late_pct=pct(t["late"], t["observed"]),
                 ontime_pct=pct(t["ontime"], t["observed"]))
        totals[k] = t
    agg = defaultdict(Counter)
    for r in window(read_csv(CDC_ROUTES), 30):
        for f in ("scheduled", "cancelled", "observed", "late"):
            agg[r["route"]][f] += int(r[f] or 0)
    league = sorted(({"route": rn, **c, "cancel_pct": pct(c["cancelled"], c["scheduled"]), "late_pct": pct(c["late"], c["observed"])}
                     for rn, c in agg.items() if c["scheduled"] >= 20), key=lambda x: (-(x["cancel_pct"] or 0), -x["cancelled"]))
    write_json(CDC_FILE, {
        "updated": now_syd().isoformat(timespec="seconds"), "name": "CDC NSW", "region": 14,
        "since": cdc_start(), "days_tracked": len(rows),
        "routes": sorted({cross["routes"].get(r, r) for r in cross.get("nb_routes", [])}, key=lambda x: (len(x), x)),
        "today": today_detail, "totals": totals, "league": league[:10],
        "daily": [{"date": r["date"], **{k: int(r.get(k) or 0) for k in ("scheduled", "cancelled", "observed", "late", "ontime")}} for r in rows[-90:]],
    })


def run_cross(cross, seen, today, stamp, dates):
    if not cross or not cross.get("nb_routes"):
        return
    if not cdc_start():
        os.makedirs(HIST, exist_ok=True)
        with open(CDC_START, "w") as f:
            f.write(stamp)
    rows = log_cross_cancellations(cross, seen, stamp)
    start_stamp = cdc_start()
    detail = {}
    for date in dates:
        if start_stamp and date < start_stamp[:10]:
            continue
        state = load_state(date)
        daily, route_rows, gaps, cxl, planned_rows = cross_day(cross, date, rows, state, start_stamp)
        hour = daily.pop("_hour", None)
        upsert_csv(CDC_DAILY, CDC_DAILY_FIELDS, [daily], ["date"])
        upsert_csv(CDC_ROUTES, CDC_ROUTES_FIELDS, route_rows, ["date", "route"])
        if date == iso(today):
            due = daily["cancelled"]
            detail = {**daily, "cancel_pct": pct(daily["cancelled"], daily["scheduled"]),
                      "ontime_pct": pct(daily["ontime"], daily["observed"]), "late_pct": pct(daily["late"], daily["observed"]),
                      "due": due, "ahead": max(len(cxl) - due, 0), "gaps": gaps,
                      "trips": [{"start_time": r["start_time"], "route": r["route"], "headsign": r["headsign"], "trip_id": r["trip_id"],
                                 "from": ((cross["trips"].get(r["trip_id"]) or [])[4:5] or [""])[0]}
                                for r in sorted(cxl, key=lambda r: r["start_time"] or "99")],
                      "planned": planned_live(planned_rows)["planned_trips"], "last_hour": hour}
    build_cross_outputs(cross, today, detail)


def main():
    os.makedirs(DATA, exist_ok=True)
    old = os.path.join(DATA, "static_r8.json")  # replaced by cache/
    if os.path.exists(old):
        os.remove(old)
    hdr = headers()
    regions = load_regions(hdr)
    home = regions[HOME_CODE]
    cross = regions.get(CROSS_CODE) if regions.get(CROSS_CODE, {}).get("trips") else None
    try:   # change log is an extra; never let it break tracking
        check_network(regions)
    except Exception as exc:
        print("network check skipped:", exc)
    prefix_to_code, school_routes = {}, set()
    for code, reg in regions.items():
        for aid in reg.get("agencies", {}):
            prefix_to_code[aid] = code
        school_routes.update(reg.get("school_routes", []))

    migrate_school_exclusion(home)
    migrate_start_measure()
    SCHOOL_ROUTE_NAMES_CACHE.update(home["routes"].get(r, r) for r in home.get("school_routes", []))
    status = "ok"
    try:
        seen = read_feed(hdr, prefix_to_code, home, school_routes, cross)
    except Exception as exc:
        seen = []
        status = f"feed error: {exc}"
        print(status)
    try:   # audit only; never let it break tracking
        record_feed_checks()
    except Exception as exc:
        print("feed checks not recorded:", exc)

    # home cancellations -> permanent trip-level log
    cxl_rows = read_csv(CXL_LOG)
    known = {(r["service_date"], r["trip_id"]) for r in cxl_rows}
    stamp = now_syd().isoformat(timespec="seconds")
    new = []
    for s in seen:
        if s["code"] == HOME_CODE and s["cancelled"] and (s["date"], s["trip_id"]) not in known:
            known.add((s["date"], s["trip_id"]))
            info = home["trips"].get(s["trip_id"])
            new.append({"service_date": s["date"], "trip_id": s["trip_id"],
                        "route": home["routes"].get(s["route_id"], s["route_id"]),
                        "start_time": s["start_time"] or (info[2] if info else ""),
                        "headsign": info[1] if info else "", "first_seen": stamp,
                        "school": "yes" if s["school"] else ""})
    # A trip marked cancelled that later shows up running was reinstated: stop counting it.
    running = {(s["date"], s["trip_id"]) for s in seen
               if s["code"] == HOME_CODE and not s["cancelled"] and (s["delay"] is not None or s["start_delay"] is not None)}
    changed = False
    for r in cxl_rows:
        if not r.get("reinstated") and (r["service_date"], r["trip_id"]) in running:
            r["reinstated"] = stamp
            changed = True
    if new:
        cxl_rows.extend(new)
    moved = fix_after_midnight(cxl_rows, home)   # run every time (it used to be skipped when new rows were logged)
    if new or changed or moved:
        write_csv(CXL_LOG, CXL_FIELDS, cxl_rows)
    if status == "ok":
        try:   # planned cancellations are an extra; never let them break tracking
            tag_planned(hdr, home, cross, cxl_rows)
        except Exception as exc:
            print("planned cancellations not checked:", exc)
    print(f"Feed trips: {len(seen)}; new home cancellations: {len(new)}")

    touched = apply_observations(seen)
    HOME_TRIPS.update(home["trips"])
    occ_now = read_occupancy(hdr, home, cross) if status == "ok" else {}
    if occ_now:
        record_occupancy(occ_now)
    fleet_ok = False
    try:   # "Find a bus" is an extra; never let it break tracking
        write_fleet(iso(now_syd().date()))
        fleet_ok = True
        try:   # one-off (11 Dec 2026): rebuild trip stats now if the file still holds per-trip late counts
            ts = read_json(TRIP_STATS, {}) or {}
            if any(v[2] is not None for d in (ts.get("slots") or {}).values() for t in d.values() for v in t.values()) \
                    and os.path.isdir(TRIPS_HIST):
                build_trip_stats()
        except Exception as exc:
            print("trip stats not rebuilt:", exc)
        try:
            log_untracked(iso(now_syd().date()))
        except Exception as exc:
            print("untracked-bus log not written:", exc)
        try:
            log_positions(iso(now_syd().date()))
        except Exception as exc:
            print("position log not written:", exc)
    except Exception as exc:
        print("fleet data not written:", exc)
    ghost_live = {}
    if fleet_ok:
        try:   # ghost buses are an extra; never let them break tracking
            ghost_live = record_ghosts(home, cross, iso(now_syd().date()), seen, cxl_rows)
            print("Ghost buses:", ghost_live.get("ghost_count"), ghost_live.get("ghost_status", ""))
        except Exception as exc:
            print("ghost buses not worked out:", exc)
    today = now_syd().date()
    write_timetable(home, iso(today), cross)
    dates = sorted(set(touched) | {iso(today), iso(today - dt.timedelta(days=1))})
    # Only yesterday and today: once the feed starts showing tomorrow's trips, a "tomorrow" row would be all zeros
    # and drag down the Stats averages and day count.
    dates = [d for d in dates if iso(today - dt.timedelta(days=1)) <= d <= iso(today)]
    live_extra = {}
    for date in dates:
        if day_frozen(date, today):   # yesterday's rows are final once its per-trip file is saved
            continue
        state = touched.get(date) or load_state(date)
        daily, route_rows, gaps, late_trips, cxl_today, school_cxl = home_day(home, date, cxl_rows, state)
        hour = daily.pop("_hour", None)
        cxl_all_n = daily.pop("_cxl_all", daily["cancelled"])
        cxl_region_n = daily.pop("_cxl_region", cxl_all_n)
        planned_rows = daily.pop("_planned", [])
        upsert_csv(R8_DAILY, R8_DAILY_FIELDS, [daily], ["date"],
                   keep_max=())
        upsert_csv(R8_ROUTES, R8_ROUTES_FIELDS, route_rows, ["date", "route"])
        reg_rows = region_rows(regions, date, state)
        for r in reg_rows:   # Keolis: use the permanent log, which drops trips that ran after all
            if r["code"] == HOME_CODE:   # whole-day basis, same as the other regions in this table
                r["cancelled"] = cxl_region_n
        # Other regions: a full-day record can go down (a cancelled trip reinstated); a record started mid-day
        # (cache lost) keeps the larger figure so history isn't cut.
        upsert_csv(REGIONS_DAILY, REGIONS_FIELDS, [r for r in reg_rows if r["code"] != HOME_CODE], ["date", "code"],
                   keep_max=() if full_day_state(date, state) else ("cancelled",))
        upsert_csv(REGIONS_DAILY, REGIONS_FIELDS, [r for r in reg_rows if r["code"] == HOME_CODE], ["date", "code"])
        if date == iso(today):
            due = daily["cancelled"]
            live_extra = {
                "count_due": due, "count_ahead": max(cxl_all_n - due, 0),
                "scheduled": daily["scheduled"], "count": daily["cancelled"],
                "cancel_pct": pct(daily["cancelled"], daily["scheduled"]),
                "observed": daily["observed"], "late": daily["late"], "late_pct": pct(daily["late"], daily["observed"]),
                "avg_late_min": round(daily["late_minutes"] / daily["late"], 1) if daily["late"] else None,
                "ontime": daily["ontime"], "ontime_pct": pct(daily["ontime"], daily["observed"]),
                "anywhere_late_pct": pct(daily["anywhere_late"], daily["anywhere_observed"]),
                "am": {"scheduled": daily["am_scheduled"], "cancelled": daily["am_cancelled"]},
                "pm": {"scheduled": daily["pm_scheduled"], "cancelled": daily["pm_cancelled"]},
                "gaps": gaps, "late_groups": late_trips, "last_hour": hour,
                "trips": [{**{k: r[k] for k in ("start_time", "route", "headsign", "trip_id")},
                           "from": ((home["trips"].get(r["trip_id"]) or [])[4:5] or [""])[0]}
                          for r in sorted(cxl_today, key=lambda r: r["start_time"] or "99")],
                "active": live_active(home, date, load_state(date), occ_now, cross),
                "departed": live_departed(home, date, load_state(date), cross),
                **planned_live(planned_rows),
            }
    # Lock yesterday only after the loop above has given it one last whole-day update (21 Dec 2026: before, the
    # per-trip file was saved first, so a day could lock with an update from hours earlier and miss night trips).
    finalise_trips(home, cxl_rows)
    try:
        apply_row_corrections()
    except Exception as exc:
        print("row corrections not applied:", exc)
    if live_extra:
        live_extra.update(ghost_live)
    try:  # CDC tracking is an extra; never let it break the Keolis figures
        run_cross(cross, seen, today, stamp, dates)
    except Exception as exc:
        print("CDC figures not built:", exc)
    prune_state({iso(today - dt.timedelta(days=i)) for i in range(0, 3)} | set(touched))
    build_outputs(today, live_extra, status)
    if status != "ok":
        sys.exit(1)


if __name__ == "__main__":
    main()
