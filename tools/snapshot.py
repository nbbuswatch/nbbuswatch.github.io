"""Keep a permanent record of the headline figures each time the data updates, so any receipt number
(on a post, or on an image made with the site's "Share these numbers" button) can be checked later,
even after the monthly history squash.

  python tools/snapshot.py   -> run by the collector after each update; appends one row per new 'updated'

Writes data/history/snapshots/YYYY-MM.csv (Sydney month). Site share images carry a ref like
BW-041226-0743-SITE-T: the date and time (HHMM) match the 'updated' column here.
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
OUT = os.path.join(DATA, "history", "snapshots")
COLS = ["updated", "ref_stamp", "date", "today_cancelled", "today_scheduled", "today_cancel_pct", "today_late_pct",
        "longest_gap_min", "longest_gap_route", "d7_cancelled", "d7_scheduled", "d7_cancel_pct", "d7_late_pct",
        "d30_cancelled", "d30_scheduled", "d30_cancel_pct", "d30_late_pct", "worst_route", "worst_route_cancelled",
        "worst_route_scheduled"]


def load(name):
    with open(os.path.join(DATA, name)) as fh:
        return json.load(fh)


def main():
    try:
        L, S = load("live.json"), load("summary.json")
    except (OSError, ValueError) as exc:
        print("snapshot skipped:", exc)
        return
    up = L.get("updated") or ""
    if len(up) < 16:
        return
    path = os.path.join(OUT, up[:7] + ".csv")
    if os.path.exists(path):
        with open(path, newline="") as fh:
            last = None
            for last in csv.DictReader(fh):
                pass
        if last and last.get("updated") == up:
            return   # nothing new since the last run
    g = max((x for x in (L.get("gaps") or []) if x.get("gap_min")), key=lambda x: x["gap_min"], default={})
    t7, t30 = (S.get("totals") or {}).get("7") or {}, (S.get("totals") or {}).get("30") or {}
    w = (S.get("league") or [{}])[0]
    row = {"updated": up, "ref_stamp": f"{up[8:10]}{up[5:7]}{up[2:4]}-{up[11:13]}{up[14:16]}", "date": L.get("date"),
           "today_cancelled": L.get("count"), "today_scheduled": L.get("scheduled"),
           "today_cancel_pct": L.get("cancel_pct"), "today_late_pct": L.get("late_pct"),
           "longest_gap_min": g.get("gap_min", ""), "longest_gap_route": f"{g['route']} to {g['headsign']}" if g else "",
           "d7_cancelled": t7.get("cancelled"), "d7_scheduled": t7.get("scheduled"), "d7_cancel_pct": t7.get("cancel_pct"),
           "d7_late_pct": t7.get("late_pct"), "d30_cancelled": t30.get("cancelled"), "d30_scheduled": t30.get("scheduled"),
           "d30_cancel_pct": t30.get("cancel_pct"), "d30_late_pct": t30.get("late_pct"),
           "worst_route": w.get("route", ""), "worst_route_cancelled": w.get("cancelled", ""), "worst_route_scheduled": w.get("scheduled", "")}
    os.makedirs(OUT, exist_ok=True)
    new = not os.path.exists(path)
    with open(path, "a", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=COLS)
        if new:
            wr.writeheader()
        wr.writerow(row)


if __name__ == "__main__":
    main()
