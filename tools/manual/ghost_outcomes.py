"""One-off study (18 Dec 2026): what happened later to trips the site showed as "No GPS seen"?

Walks every saved copy of data/live.json and data/departed.json (one about every 5 minutes) for each day,
notes when each trip first and last showed as no-GPS, and then what the end of the day says about it:
a bus reported on it later (it ran), it was cancelled later (it didn't), or nothing changed (unknown).
Prints grouped counts only. Run from a clone that has the history of those two files.
"""
import collections, csv, datetime as dt, json, subprocess, sys
from zoneinfo import ZoneInfo

SYD = ZoneInfo("Australia/Sydney")
DAYS = sys.argv[1].split(",")
REPO = sys.argv[2] if len(sys.argv) > 2 else "."


def git(*a, inp=None):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True, input=inp).stdout


def blobs(commits, path):
    """{commit: parsed json} using one cat-file batch."""
    req = "".join(f"{c}:{path}\n" for c in commits)
    out = subprocess.run(["git", "-C", REPO, "cat-file", "--batch"], input=req.encode(), capture_output=True).stdout
    res, i = {}, 0
    for c in commits:
        nl = out.index(b"\n", i)
        head = out[i:nl].split()
        if len(head) < 3 or head[1] == b"missing":
            i = nl + 1
            continue
        n = int(head[2])
        body = out[nl + 1: nl + 1 + n]
        i = nl + 1 + n + 1
        try:
            res[c] = json.loads(body)
        except ValueError:
            pass
    return res


cxl = list(csv.DictReader(open(f"{REPO}/data/cancellations.csv")))
tot = collections.Counter()
lag_seen, lag_cxl, age_unresolved = [], [], []
by_age = collections.Counter()
for day in DAYS:
    start = dt.datetime.fromisoformat(day + "T00:00").replace(tzinfo=SYD)
    end = start + dt.timedelta(days=1, hours=4)
    log = git("log", "origin/main", "--format=%H %cI", f"--since={start.isoformat()}", f"--until={end.isoformat()}",
              "--", "data/live.json").split("\n")
    commits = [(l.split()[0], dt.datetime.fromisoformat(l.split()[1]).astimezone(SYD)) for l in log if l.strip()]
    commits.reverse()
    lives = blobs([c for c, _ in commits], "data/live.json")
    deps = blobs([c for c, _ in commits], "data/departed.json")
    flagged = {}   # tid -> [first time, last time]
    for c, t in commits:
        L = lives.get(c) or {}
        if L.get("date") != day:
            continue
        g = set(L.get("ghosts", [])) | set((deps.get(c) or {}).get("ghosts", []))
        for tid in g:
            if tid.startswith("c:"):
                continue
            f = flagged.setdefault(tid, [t, t])
            f[1] = t
    # end of the day: which of them had a bus report, or were cancelled
    fl_log = git("log", "origin/main", "-1", "--format=%H", f"--until={(start + dt.timedelta(hours=23, minutes=59)).isoformat()}",
                 "--", "data/fleet.json").strip()
    fleet = blobs([fl_log], "data/fleet.json").get(fl_log, {}) if fl_log else {}
    ran = set(fleet.get("trips", {})) if fleet.get("date") == day else set()
    cancelled = {}
    for r in cxl:
        if r["service_date"] == day and not r.get("reinstated"):
            cancelled[r["trip_id"]] = dt.datetime.fromisoformat(r["first_seen"]).astimezone(SYD)
    last_commit_t = commits[-1][1] if commits else None
    for tid, (t0, t1) in flagged.items():
        mins = (t1 - t0).total_seconds() / 60
        if tid in ran:
            k = "bus reported on it later (ran)"
            lag_seen.append(mins)
        elif tid in cancelled:
            k = "cancelled later (didn't run)"
            lag_cxl.append((cancelled[tid] - t0).total_seconds() / 60)
        else:
            k = "never resolved"
        tot[k] += 1
        if k != "never resolved":
            band = "<15 min" if mins < 15 else ("15-30" if mins < 30 else ("30-60" if mins < 60 else "60+"))
            by_age[(k, band)] += 1
    print(day, "commits", len(commits), "flagged", len(flagged))


def q(v):
    v = sorted(v)
    return (len(v), v[len(v) // 2] if v else None, v[int(len(v) * 0.9)] if v else None)


print("\n== Trips ever shown as No GPS seen (Keolis), 11-17 Dec ==")
for k, n in tot.most_common():
    print(f"{k:36s} {n}")
print("\nResolved after how long shown as no-GPS:")
for k in sorted(by_age):
    print(k, by_age[k])
print("bus seen later: n, median min flagged, 90th:", q(lag_seen))
print("cancelled later: n, median min from flag to cancel, 90th:", q(lag_cxl))
