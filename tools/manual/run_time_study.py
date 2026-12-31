"""Manual study (run by hand from the run-time-study workflow, never on a schedule).

Downloads the Keolis Region 8 (GSBC008) timetable, then polls the TfNSW GTFS-realtime trip
updates and vehicle positions every INTERVAL seconds for MINUTES minutes, and writes compact
CSV files to OUTDIR for an offline look at scheduled vs actual running and terminus layovers.
Nothing is written to the site or committed.

Usage: python run_time_study.py OUTDIR MINUTES [INTERVAL] [TAG]
"""
import csv
import datetime as dt
import gzip
import io
import json
import os
import sys
import time
import zipfile
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo

import requests
from google.transit import gtfs_realtime_pb2

API = "https://api.transport.nsw.gov.au/v1/gtfs"
CODE = "GSBC008"
SYD = ZoneInfo("Australia/Sydney")
BOX = (-33.90, -33.55, 151.10, 151.36)   # lat min, lat max, lon min, lon max (Northern Beaches + lower north shore + city run)


def hdr():
    key = os.environ.get("TFNSW_API_KEY", "").strip()
    if not key:
        sys.exit("TFNSW_API_KEY missing")
    return {"Authorization": f"apikey {key}"}


def rows(z, name):
    if name not in z.namelist():
        return
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, "utf-8-sig"))


def secs(t):
    try:
        h, m, s = (int(x) for x in t.split(":"))
        return h * 3600 + m * 60 + s
    except Exception:
        return None


def static(out, h, days):
    r = requests.get(f"{API}/schedule/buses/{CODE}", headers=h, timeout=600)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    info = {"files": z.namelist(), "bytes": len(r.content)}
    wd = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    active = defaultdict(set)
    for c in rows(z, "calendar.txt"):
        s = dt.datetime.strptime(c["start_date"], "%Y%m%d").date()
        e = dt.datetime.strptime(c["end_date"], "%Y%m%d").date()
        for d in days:
            if s <= d <= e and c.get(wd[d.weekday()]) == "1":
                active[c["service_id"]].add(d.isoformat())
    for c in rows(z, "calendar_dates.txt"):
        d = dt.datetime.strptime(c["date"], "%Y%m%d").date().isoformat()
        if d not in {x.isoformat() for x in days}:
            continue
        if c.get("exception_type") == "1":
            active[c["service_id"]].add(d)
        elif c.get("exception_type") == "2":
            active[c["service_id"]].discard(d)
    routes = {}
    for x in rows(z, "routes.txt"):
        routes[x["route_id"]] = [(x.get("route_short_name") or x["route_id"]).strip(), x.get("route_type", ""),
                                 x.get("route_desc", "")]
    trips, fields = {}, None
    block_fill = Counter()
    for t in rows(z, "trips.txt"):
        fields = fields or list(t.keys())
        block_fill["all"] += 1
        if (t.get("block_id") or "").strip():
            block_fill["with_block"] += 1
        ds = sorted(active.get(t["service_id"], ()))
        if not ds:
            continue
        trips[t["trip_id"]] = {"route_id": t["route_id"], "dates": ds, "dir": t.get("direction_id", ""),
                               "block": (t.get("block_id") or "").strip(), "head": (t.get("trip_headsign") or "").strip(),
                               "shape": t.get("shape_id", ""), "service": t["service_id"]}
    info["trips_fields"] = fields
    info["block_fill"] = dict(block_fill)
    stops = {}
    for s in rows(z, "stops.txt"):
        stops[s["stop_id"]] = s
    with gzip.open(os.path.join(out, "stop_times.csv.gz"), "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["trip_id", "seq", "stop_id", "arr", "dep", "dist", "timepoint", "pickup", "dropoff"])
        st_fields = None
        for st in rows(z, "stop_times.txt"):
            st_fields = st_fields or list(st.keys())
            if st["trip_id"] not in trips:
                continue
            w.writerow([st["trip_id"], st["stop_sequence"], st["stop_id"], secs(st.get("arrival_time") or ""),
                        secs(st.get("departure_time") or ""), st.get("shape_dist_traveled", ""), st.get("timepoint", ""),
                        st.get("pickup_type", ""), st.get("drop_off_type", "")])
        info["stop_times_fields"] = st_fields
    used = set()
    with gzip.open(os.path.join(out, "stop_times.csv.gz"), "rt") as f:
        for r_ in csv.DictReader(f):
            used.add(r_["stop_id"])
    with gzip.open(os.path.join(out, "stops.csv.gz"), "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["stop_id", "name", "lat", "lon", "parent"])
        for sid in used:
            s = stops.get(sid, {})
            w.writerow([sid, s.get("stop_name", ""), s.get("stop_lat", ""), s.get("stop_lon", ""), s.get("parent_station", "")])
    with gzip.open(os.path.join(out, "trips.json.gz"), "wt") as f:
        json.dump({"routes": routes, "trips": trips}, f)
    for extra in ("agency.txt", "feed_info.txt", "calendar.txt", "calendar_dates.txt"):
        if extra in z.namelist():
            with open(os.path.join(out, extra), "wb") as f:
                f.write(z.read(extra))
    with open(os.path.join(out, "static_info.json"), "w") as f:
        json.dump(info, f, indent=1)
    print("static:", len(trips), "trips in window; block_id filled", block_fill)
    return trips, routes


def stu_row(s):
    a = s.arrival if s.HasField("arrival") else None
    d = s.departure if s.HasField("departure") else None
    return [s.stop_sequence, s.stop_id,
            a.time if a is not None and a.HasField("time") else "", a.delay if a is not None and a.HasField("delay") else "",
            d.time if d is not None and d.HasField("time") else "", d.delay if d is not None and d.HasField("delay") else "",
            s.schedule_relationship]


def main():
    out, minutes = sys.argv[1], float(sys.argv[2])
    interval = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    tag = sys.argv[4] if len(sys.argv) > 4 else "run"
    os.makedirs(out, exist_ok=True)
    h = hdr()
    today = dt.datetime.now(SYD).date()
    trips = {}
    if not os.environ.get("SKIP_STATIC"):
        trips, _ = static(out, h, [today - dt.timedelta(days=1), today, today + dt.timedelta(days=1)])
    known = set(trips)
    tuf = gzip.open(os.path.join(out, f"tu_{tag}.csv.gz"), "wt", newline="")
    vpf = gzip.open(os.path.join(out, f"vp_{tag}.csv.gz"), "wt", newline="")
    tw, vw = csv.writer(tuf), csv.writer(vpf)
    tw.writerow(["poll", "feed_ts", "trip_id", "route_id", "start_date", "start_time", "rel", "veh_id", "veh_label", "tu_ts",
                 "tu_delay", "n_stu", "first_seq", "first_stop", "first_arr", "first_arr_delay", "first_dep", "first_dep_delay",
                 "first_rel", "last_seq", "last_stop", "last_arr", "last_arr_delay", "last_dep", "last_dep_delay", "last_rel"])
    vw.writerow(["poll", "veh_id", "veh_label", "trip_id", "route_id", "start_date", "start_time", "rel", "cur_seq",
                 "stop_id", "status", "lat", "lon", "bearing", "speed", "ts", "occ"])
    end = time.time() + minutes * 60
    polls = errs = 0
    prefixes = set()
    while time.time() < end:
        t0 = time.time()
        poll = int(t0)
        try:
            r = requests.get(f"{API}/realtime/buses", headers=h, timeout=60)
            r.raise_for_status()
            fm = gtfs_realtime_pb2.FeedMessage()
            fm.ParseFromString(r.content)
            for e in fm.entity:
                if not e.HasField("trip_update"):
                    continue
                tu = e.trip_update
                td = tu.trip
                base = td.trip_id.rsplit("_", 1)[0] if "_" in td.trip_id else td.trip_id
                rid = td.route_id or ""
                if td.trip_id in known or base in known:
                    if "_" in rid:
                        prefixes.add(rid.split("_")[0])
                elif not (rid and "_" in rid and rid.split("_")[0] in prefixes):
                    continue
                stus = list(tu.stop_time_update)
                f_ = stu_row(stus[0]) if stus else [""] * 7
                l_ = stu_row(stus[-1]) if stus else [""] * 7
                tw.writerow([poll, fm.header.timestamp, td.trip_id, rid, td.start_date, td.start_time, td.schedule_relationship,
                             tu.vehicle.id, tu.vehicle.label, tu.timestamp, tu.delay if tu.HasField("delay") else "", len(stus)]
                            + f_ + l_)
        except Exception as exc:
            errs += 1
            print("tu error", exc)
        try:
            r = requests.get(f"{API}/vehiclepos/buses", headers=h, timeout=60)
            r.raise_for_status()
            fm = gtfs_realtime_pb2.FeedMessage()
            fm.ParseFromString(r.content)
            for e in fm.entity:
                if not e.HasField("vehicle"):
                    continue
                v = e.vehicle
                if not v.HasField("position"):
                    continue
                p = v.position
                td = v.trip
                base = td.trip_id.rsplit("_", 1)[0] if "_" in td.trip_id else td.trip_id
                inbox = BOX[0] <= p.latitude <= BOX[1] and BOX[2] <= p.longitude <= BOX[3]
                if not (inbox or td.trip_id in known or base in known):
                    continue
                vw.writerow([poll, v.vehicle.id, v.vehicle.label, td.trip_id, td.route_id, td.start_date, td.start_time,
                             td.schedule_relationship, v.current_stop_sequence if v.HasField("current_stop_sequence") else "",
                             v.stop_id, v.current_status if v.HasField("current_status") else "",
                             round(p.latitude, 6), round(p.longitude, 6), round(p.bearing, 1) if p.HasField("bearing") else "",
                             round(p.speed, 2) if p.HasField("speed") else "", v.timestamp,
                             v.occupancy_status if v.HasField("occupancy_status") else ""])
        except Exception as exc:
            errs += 1
            print("vp error", exc)
        polls += 1
        if polls % 20 == 0:
            tuf.flush(); vpf.flush()
            print(dt.datetime.now(SYD).strftime("%H:%M"), "polls", polls, "errors", errs, flush=True)
        time.sleep(max(1, interval - (time.time() - t0)))
    tuf.close(); vpf.close()
    with open(os.path.join(out, f"poll_info_{tag}.json"), "w") as f:
        json.dump({"polls": polls, "errors": errs, "interval": interval, "prefixes": sorted(prefixes),
                   "ended": dt.datetime.now(SYD).isoformat(timespec="seconds")}, f)
    print("done", polls, "polls", errs, "errors")


if __name__ == "__main__":
    main()
