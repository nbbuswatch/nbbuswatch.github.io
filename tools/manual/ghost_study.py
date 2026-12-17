"""One-off study (18 Dec 2026): can we tell whether a "No GPS seen" trip actually ran?

Runs on GitHub (needs TFNSW_API_KEY and full git history of data/). Prints grouped counts only: no fleet
numbers, no bus codes, no single trips (owner's rule), apart from the one trip the owner asked about.

Method ("block test"): TfNSW's timetable gives each trip a block_id, the chain of trips one bus works in a
day. For a no-GPS trip we look up the trips just before and after it in its block, find which bus ran those
(end-of-day data/fleet.json from git history), and then check that bus in the position log
(data/history/positions/<day>.csv, daily bus codes) during the no-GPS trip:
  - seen on another trip, or parked, during it      -> that bus didn't run it
  - not seen at all, then turns up at the far end on time -> ran with its tracker off (or ran empty)
The same test is run on trips cancelled before they were due, as a check on how often a cancelled trip
looks like it "ran" by this test. Also takes one live look at the trip-updates feed for today's no-GPS trips.
"""
import collections, csv, datetime as dt, json, math, os, subprocess, sys

sys.path.insert(0, os.getcwd())
import collector as C  # noqa: E402
from google.transit import gtfs_realtime_pb2  # noqa: E402

SYD = C.SYD
DAYS = [d for d in sys.argv[1].split(",")] if len(sys.argv) > 1 else []
ASK = ("2026-12-18", "144", "06:00")   # the trip the owner asked about


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True).stdout


def file_at(commit, path):
    out = git("show", f"{commit}:{path}")
    try:
        return json.loads(out)
    except ValueError:
        return None


def last_commit_before(utc_iso, path):
    return git("log", "origin/main", "-1", "--format=%H", f"--until={utc_iso}", "--", path).strip()


def km(a, b, c, d):
    return C.km_between(a, b, c, d)


hdr = C.headers() if hasattr(C, "headers") else {"Authorization": f"apikey {os.environ['TFNSW_API_KEY'].strip()}"}
z = C.gtfs_zip(hdr, C.HOME_CODE)
names = z.namelist()
trip_hdr = next(C.zrows(z, "trips.txt"))
print("trips.txt columns:", sorted(trip_hdr))
days_d = [dt.date.fromisoformat(d) for d in DAYS]
active = C.service_dates(z, days_d)
routes = {r["route_id"]: (r.get("route_short_name") or "").strip() for r in C.zrows(z, "routes.txt")}
trips, has_block = {}, 0
for t in C.zrows(z, "trips.txt"):
    trips[t["trip_id"]] = (t["route_id"], t.get("block_id", "") or "", t["service_id"], t.get("trip_headsign", ""))
    has_block += bool(t.get("block_id"))
print(f"trips: {len(trips)}, with block_id: {has_block}")
first, last = {}, {}
for s in C.zrows(z, "stop_times.txt"):
    tid = s["trip_id"]
    if tid not in trips:
        continue
    try:
        seq = int(s["stop_sequence"])
    except ValueError:
        continue
    m = C.hhmm_to_min((s.get("departure_time") or s.get("arrival_time") or "")[:5])
    if m is None:
        continue
    if tid not in first or seq < first[tid][0]:
        first[tid] = (seq, s["stop_id"], m)
    if tid not in last or seq > last[tid][0]:
        last[tid] = (seq, s["stop_id"], C.hhmm_to_min((s.get("arrival_time") or s.get("departure_time"))[:5]))
stops = {}
for x in C.zrows(z, "stops.txt"):
    try:
        stops[x["stop_id"]] = (float(x["stop_lat"]), float(x["stop_lon"]))
    except (KeyError, ValueError):
        pass

cxl_all = C.read_csv(C.CXL_LOG)
res = collections.Counter()
by_hour = collections.Counter()
asked = None
for day in DAYS:
    # end of the Sydney day in UTC: fleet.json is reset at midnight
    end_syd = dt.datetime.fromisoformat(day + "T23:59:30").replace(tzinfo=SYD)
    until = end_syd.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if day == ASK[0]:   # today: use the newest copy
        until = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cm = last_commit_before(until, "data/fleet.json")
    fleet = file_at(cm, "data/fleet.json") or {}
    if fleet.get("date") != day:
        print(day, "no fleet file for the day"); continue
    bus_of = fleet.get("trips", {})
    live = file_at(last_commit_before(until, "data/live.json"), "data/live.json") or {}
    dep = file_at(last_commit_before(until, "data/departed.json"), "data/departed.json") or {}
    ghosts = {g for g in (live.get("ghosts", []) + dep.get("ghosts", [])) if not g.startswith("c:")}
    cancelled_early = set()
    for r in cxl_all:
        if r["service_date"] != day or r.get("reinstated") or r.get("school"):
            continue
        h, mm = map(int, r["start_time"].split(":"))
        fs = r["first_seen"]
        lag = (int(fs[11:13]) * 60 + int(fs[14:16]) + (1440 if fs[:10] > day else 0)) - (h * 60 + mm)
        if lag < 0:
            cancelled_early.add(r["trip_id"])
    pos_path = os.path.join(C.POSITIONS_DIR, f"{day}.csv")
    pos = collections.defaultdict(list)
    if os.path.exists(pos_path):
        for r in csv.DictReader(open(pos_path)):
            try:
                h, mm, ss = map(int, r["time"].split(":"))
                t = h * 60 + mm + ss / 60 - int(r["gps_age_s"] or 0) / 60
                pos[r["bus"]].append((t, float(r["lat"]), float(r["lon"]), r["on_trip"], r["depot"]))
            except ValueError:
                pass
    else:
        print(day, "no position log"); continue
    for v in pos.values():
        v.sort()
    run_today = [tid for tid, (rid, blk, sid, hs) in trips.items() if day in active.get(sid, set()) and tid in first]
    blocks = collections.defaultdict(list)
    for tid in run_today:
        if trips[tid][1]:
            blocks[trips[tid][1]].append((first[tid][2], tid))
    for b in blocks.values():
        b.sort()
    pos_in_block = {tid: (blk, i) for blk, lst in blocks.items() for i, (_, tid) in enumerate(lst)}

    def judge(tid):
        rid, blk, sid, hs = trips[tid]
        if not blk or tid not in pos_in_block:
            return "no block info"
        lst = blocks[blk]
        i = pos_in_block[tid][1]
        prev_t = lst[i - 1][1] if i > 0 else None
        next_t = lst[i + 1][1] if i + 1 < len(lst) else None
        X = bus_of.get(next_t) if next_t else None
        Xp = bus_of.get(prev_t) if prev_t else None
        if not X and not Xp:
            return "trips either side also had no bus"   # whole run missing: likely not run (or all dark)
        X = X or Xp
        code = C.pos_code(day, X)
        rows = pos.get(code, [])
        s0, s1 = first[tid][2], last[tid][2]
        if s0 >= 1440:
            return "after midnight (skipped)"
        a = stops.get(first[tid][1]); zz = stops.get(last[tid][1])
        during = [r for r in rows if s0 + 2 <= r[0] <= s1 - 2]
        if during:
            if any(r[3] == "1" for r in during):
                return "bus was on another trip during it"
            moved = max(km(during[0][1], during[0][2], r[1], r[2]) for r in during)
            if moved < 0.5:
                return "bus seen parked during it"
            return "bus seen moving, not logged on a trip"
        after = [r for r in rows if r[0] > s0 + 2]
        before = [r for r in rows if r[0] <= s0 + 2]
        if not after:
            return "bus not seen again"
        n = after[0]
        near_end = zz and km(n[1], n[2], zz[0], zz[1]) <= 1.0
        if near_end and n[0] <= s1 + 30:
            if before and a and km(before[-1][1], before[-1][2], a[0], a[1]) > 1.5 and before[-1][0] > s0 - 30:
                return "bus somewhere else just before, then at the far end (dark)"
            return "bus dark during it, then at the far end on time"
        if near_end:
            return "bus dark, then at the far end late (30+ min)"
        return "bus dark, then turned up somewhere else"

    for tid in ghosts:
        if tid not in trips:
            res[("no-GPS", "not in timetable")] += 1; continue
        k = judge(tid)
        res[("no-GPS", k)] += 1
        if first.get(tid):
            by_hour[(first[tid][2] // 60, k)] += 1
        if day == ASK[0] and routes.get(trips[tid][0]) == ASK[1] and first.get(tid) and \
                first[tid][2] == C.hhmm_to_min(ASK[2]):
            asked = k
    for tid in cancelled_early:
        if tid in trips:
            res[("cancelled early (check)", judge(tid))] += 1
    print(day, "no-GPS trips:", len(ghosts), "cancelled early:", len(cancelled_early))

print("\n== Results (counts of trips) ==")
for (kind, k), n in sorted(res.items()):
    print(f"{kind:26s} | {k:62s} | {n}")
print("\n== No-GPS by hour of first departure ==")
hrs = collections.defaultdict(collections.Counter)
for (h, k), n in by_hour.items():
    hrs[h][k] += n
for h in sorted(hrs):
    print(h, dict(hrs[h]))
print("\nThe 144 at 6:00am on 18 Dec:", asked)

# One live look at the trip-updates feed for today's no-GPS trips vs trips with a bus.
try:
    r = C.requests.get(f"{C.API}/realtime/buses", headers=hdr, timeout=120)
    feed = gtfs_realtime_pb2.FeedMessage(); feed.ParseFromString(r.content)
    live = json.load(open("data/live.json")) if os.path.exists("data/live.json") else {}
    g = {x for x in live.get("ghosts", []) if not x.startswith("c:")}
    fl = json.load(open("data/fleet.json")).get("trips", {})
    stat = collections.Counter()
    for e in feed.entity:
        if not e.HasField("trip_update"):
            continue
        tu = e.trip_update
        tid = tu.trip.trip_id
        kind = "no-GPS" if tid in g else ("bus seen" if tid in fl else None)
        if not kind:
            continue
        stat[(kind, "trips")] += 1
        stat[(kind, "has vehicle id")] += bool(tu.vehicle.id or tu.vehicle.label)
        stat[(kind, "sched_rel=" + str(tu.trip.schedule_relationship))] += 1
        stus = list(tu.stop_time_update)
        stat[(kind, "has stop updates")] += bool(stus)
        stat[(kind, "all delays zero")] += bool(stus) and all((s.departure.delay or s.arrival.delay) == 0 for s in stus)
        stat[(kind, "skipped stops")] += any(s.schedule_relationship == 1 for s in stus)
    print("\n== Trip-updates feed right now (live.json no-GPS list:", len(g), ") ==")
    for k in sorted(stat):
        print(k, stat[k])
except Exception as exc:
    print("trip-updates look failed:", exc)
