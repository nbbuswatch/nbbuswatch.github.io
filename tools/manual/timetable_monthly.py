"""Monthly timetable check (manual or end-of-month workflow, internal only).

Downloads the Keolis Region 8 (GSBC008) timetable, works out the scheduled run time of every
trip on a sample Wednesday, Saturday and Sunday, and compares it with the last snapshot kept in
the store folder. Writes this month's snapshot and a short report there, and can email the report
to the Bus Watch inbox. Nothing is published.

Usage: python tools/manual/timetable_monthly.py --store DIR [--email] [--label YYYY-MM]
"""
import argparse, csv, datetime as dt, glob, gzip, html, io, os, statistics, sys, zipfile
from collections import defaultdict
from zoneinfo import ZoneInfo
import requests

API = "https://api.transport.nsw.gov.au/v1/gtfs/schedule/buses/GSBC008"
SYD = ZoneInfo("Australia/Sydney")
BANDS = [("AM", "weekday morning peak"), ("MID", "weekday midday"), ("PM", "weekday afternoon peak"),
         ("EVE", "weekday evening"), ("SA", "Saturday"), ("SU", "Sunday")]
BN = dict(BANDS)


def rows(z, name):
    if name in z.namelist():
        with z.open(name) as f:
            yield from csv.DictReader(io.TextIOWrapper(f, "utf-8-sig"))


def secs(t):
    try:
        h, m, s = (int(x) for x in t.split(":"))
        return h * 3600 + m * 60 + s
    except Exception:
        return None


def sample_days(today):
    out, d = {}, today + dt.timedelta(days=1)
    while len(out) < 3:
        k = {2: "WD", 5: "SA", 6: "SU"}.get(d.weekday())
        if k and k not in out and not (d.month == 1 and d.day == 1):
            out[k] = d
        d += dt.timedelta(days=1)
    return out


def band(day, start):
    if day != "WD":
        return day
    h = (start % 86400) / 3600
    return "AM" if 6.5 <= h < 9.5 else "MID" if h < 15 and h >= 9.5 else "PM" if 15 <= h < 19 else "EVE"


def snapshot(today):
    key = os.environ.get("TFNSW_API_KEY", "").strip() or sys.exit("TFNSW_API_KEY missing")
    r = requests.get(API, headers={"Authorization": f"apikey {key}"}, timeout=600)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    days = sample_days(today)
    wd = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    active = defaultdict(set)
    for c in rows(z, "calendar.txt"):
        s, e = (dt.datetime.strptime(c[k], "%Y%m%d").date() for k in ("start_date", "end_date"))
        for k, d in days.items():
            if s <= d <= e and c.get(wd[d.weekday()]) == "1":
                active[c["service_id"]].add(k)
    for c in rows(z, "calendar_dates.txt"):
        d = dt.datetime.strptime(c["date"], "%Y%m%d").date()
        for k, dd in days.items():
            if d == dd:
                (active[c["service_id"]].add if c.get("exception_type") == "1" else active[c["service_id"]].discard)(k)
    routes = {x["route_id"]: (x.get("route_short_name") or x["route_id"]).strip() for x in rows(z, "routes.txt")}
    trips = {}
    for t in rows(z, "trips.txt"):
        ks = active.get(t["service_id"])
        if ks:
            trips[t["trip_id"]] = (routes.get(t["route_id"], t["route_id"]), ks)
    first, last = {}, {}
    for st in rows(z, "stop_times.txt"):
        tid = st["trip_id"]
        if tid not in trips:
            continue
        seq = int(st["stop_sequence"])
        tm = secs(st.get("departure_time") or st.get("arrival_time") or "")
        if tm is None:
            continue
        if tid not in first or seq < first[tid][0]:
            first[tid] = (seq, st["stop_id"], tm)
        if tid not in last or seq > last[tid][0]:
            last[tid] = (seq, st["stop_id"], secs(st.get("arrival_time") or "") or tm)
    names = {s["stop_id"]: s.get("stop_name", "") for s in rows(z, "stops.txt")}
    groups = defaultdict(list)
    for tid, (rt, ks) in trips.items():
        if tid not in first or tid not in last:
            continue
        a, b = first[tid], last[tid]
        run = (b[2] - a[2]) / 60
        if run <= 0 or run > 240:
            continue
        for k in ks:
            groups[(rt, a[1], b[1], band(k, a[2]))].append(run)
    snap = [dict(route=k[0], a=k[1], b=k[2], band=k[3], a_name=names.get(k[1], ""), b_name=names.get(k[2], ""),
                 n=len(v), med=statistics.median(v)) for k, v in sorted(groups.items())]
    return snap, {k: d.isoformat() for k, d in days.items()}


def save(path, snap):
    with gzip.open(path, "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(snap[0].keys()))
        w.writeheader()
        w.writerows(snap)


def load(path):
    with gzip.open(path, "rt") as f:
        out = []
        for r in csv.DictReader(f):
            r["n"], r["med"] = int(r["n"]), float(r["med"])
            out.append(r)
        return out


def compare(old, new):
    o = {(r["route"], r["a"], r["b"], r["band"]): r for r in old}
    cuts, longer, same, gone, added = [], [], 0, 0, 0
    keys = set()
    for r in new:
        k = (r["route"], r["a"], r["b"], r["band"])
        keys.add(k)
        p = o.get(k)
        if not p:
            added += 1
            continue
        if min(p["n"], r["n"]) < 2:
            continue
        d = r["med"] - p["med"]
        x = dict(route=r["route"], stretch=f"{short(r['a_name'])} to {short(r['b_name'])}", band=BN[r["band"]],
                 before=p["med"], after=r["med"], d=d)
        if d <= -1 and d / p["med"] <= -0.03:
            cuts.append(x)
        elif d >= 1 and d / p["med"] >= 0.03:
            longer.append(x)
        else:
            same += 1
    gone = sum(1 for k in o if k not in keys)
    trips_old = defaultdict(int); trips_new = defaultdict(int)
    for r in old:
        trips_old[(r["route"], r["band"][:2] if r["band"] in ("SA", "SU") else "WD")] += r["n"]
    for r in new:
        trips_new[(r["route"], r["band"][:2] if r["band"] in ("SA", "SU") else "WD")] += r["n"]
    fewer = sorted(((k, trips_old[k], trips_new.get(k, 0)) for k in trips_old
                    if trips_old[k] >= 10 and trips_new.get(k, 0) <= trips_old[k] * 0.9), key=lambda x: x[0])
    return dict(cuts=sorted(cuts, key=lambda x: x["d"]), longer=sorted(longer, key=lambda x: -x["d"]), same=same,
                gone=gone, added=added, fewer=fewer)


def short(n):
    if "," in n:
        return n.rsplit(",", 1)[1].strip() or n
    return n.strip() or "?"


DN = {"WD": "weekday", "SA": "Saturday", "SU": "Sunday"}


def report(label, prev_label, base_label, c, cb, days):
    L = [f"Bus Watch monthly timetable check, {label}", "",
         f"Timetable sampled for {days['WD']} (weekday), {days['SA']} and {days['SU']}.", ""]
    if c is None:
        L += ["First snapshot saved. Next month's check will compare against it."]
        return "\n".join(L)
    L += [f"Compared with {prev_label}: {len(c['cuts'])} route stretches and times of day cut by 1 minute or more, "
          f"{len(c['longer'])} given more time, {c['same']} about the same.", ""]
    if c["cuts"]:
        L.append("Cuts:")
        L += [f"- {x['route']} {x['stretch']}, {x['band']}: {x['before']:g} to {x['after']:g} min" for x in c["cuts"][:40]]
        L.append("")
    if c["longer"]:
        L.append("More time:")
        L += [f"- {x['route']} {x['stretch']}, {x['band']}: {x['before']:g} to {x['after']:g} min" for x in c["longer"][:20]]
        L.append("")
    if c["fewer"]:
        L.append("Fewer trips (10% or more):")
        L += [f"- {k[0]} {DN[k[1]]}: {a} to {b} trips" for k, a, b in c["fewer"]]
        L.append("")
    if cb is not None and base_label != prev_label:
        L += [f"Since {base_label}: {len(cb['cuts'])} cut, {len(cb['longer'])} given more time, {cb['same']} about the same.", ""]
    L += ["Notes: scheduled time from first to last stop, median for each time of day. A cut means 1 minute and 3% or more less. "
          "School holiday timetables can differ from term timetables. Internal check only; nothing is published."]
    return "\n".join(L)


def email(subject, text):
    import smtplib
    from email.message import EmailMessage
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        print("No GMAIL_USER / GMAIL_APP_PASSWORD: report not emailed")
        return
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = subject, f"Bus Watch <{user}>", user
    m.set_content(text)
    m.add_alternative("<pre style='white-space:pre-wrap;font-family:Arial,sans-serif;font-size:14px'>" + html.escape(text) + "</pre>", subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as s:
        s.login(user, pw)
        s.send_message(m)
    print("Emailed:", subject)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True)
    ap.add_argument("--email", action="store_true")
    ap.add_argument("--label")
    ap.add_argument("--daily", action="store_true", help="compare with the last saved daily snapshot; email only if it changed")
    a = ap.parse_args()
    if a.daily:
        return daily(a)
    today = dt.datetime.now(SYD).date()
    label = a.label or today.strftime("%Y-%m")
    os.makedirs(a.store, exist_ok=True)
    olds = sorted(p for p in glob.glob(os.path.join(a.store, "*", "snapshot.csv.gz")) if os.path.basename(os.path.dirname(p)) != label)
    snap, days = snapshot(today)
    if not snap:
        sys.exit("no trips found")
    d = os.path.join(a.store, label)
    os.makedirs(d, exist_ok=True)
    save(os.path.join(d, "snapshot.csv.gz"), snap)
    c = cb = None
    prev_label = base_label = None
    if olds:
        prev_label = os.path.basename(os.path.dirname(olds[-1])); base_label = os.path.basename(os.path.dirname(olds[0]))
        c = compare(load(olds[-1]), snap)
        cb = compare(load(olds[0]), snap)
    text = report(label, prev_label, base_label, c, cb, days)
    open(os.path.join(d, "report.txt"), "w").write(text)
    print(text)
    if a.email:
        n = 0 if c is None else len(c["cuts"])
        email(f"Bus Watch monthly timetable check {label}: " + ("baseline saved" if c is None else f"{n} cuts found"), text)


def daily(a):
    today = dt.datetime.now(SYD).date()
    os.makedirs(a.store, exist_ok=True)
    latest = os.path.join(a.store, "daily-latest.csv.gz")
    snap, days = snapshot(today)
    if not snap:
        sys.exit("no trips found")
    if not os.path.exists(latest):
        save(latest, snap)
        print("Daily baseline saved")
        return
    c = compare(load(latest), snap)
    changed = c["cuts"] or c["longer"] or c["fewer"] or (c["added"] + c["gone"]) >= 3
    if not changed:
        print("No timetable change since the last check")
        return
    prev = open(os.path.join(a.store, "daily-latest-date.txt")).read().strip() if os.path.exists(os.path.join(a.store, "daily-latest-date.txt")) else "the last saved check"
    text = report(today.isoformat(), prev, None, c, None, days)
    text = text.replace("monthly timetable check", "timetable change alert")
    text += f"\n\nPatterns that appeared: {c['added']}; dropped: {c['gone']}. Holiday or school-holiday timetables can show up as changes."
    os.makedirs(os.path.join(a.store, "changes"), exist_ok=True)
    open(os.path.join(a.store, "changes", f"{today.isoformat()}.txt"), "w").write(text)
    save(latest, snap)
    open(os.path.join(a.store, "daily-latest-date.txt"), "w").write(today.isoformat())
    print(text)
    if a.email:
        email(f"Bus Watch timetable change {today.isoformat()}: {len(c['cuts'])} cuts, {len(c['longer'])} more time", text)


if __name__ == "__main__":
    main()
