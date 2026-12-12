"""Odds for the site's Tip game (12 Dec 2026).

A free, just-for-fun points game: visitors tip on how many Keolis (Region 8) trips will be cancelled in a
time slot, for the whole network or one route. Points ("Wheel Nuts") stay on the visitor's own phone; nothing
is sent anywhere, there's no real money and no prizes.

This works out the markets and odds from past days and writes data/tip_odds.json. The page settles tips
itself from data/cancellations.csv, using the same slots and the site's own counting (school trips excluded,
reinstated trips not counted). Tips are only ever on routes, time slots or the whole network, never one bus
or one trip, so nothing can point to a driver.

Run once a day after the service day closes (workflow tips.yml): python tools/tip_odds.py
"""
import csv
import datetime as dt
import gzip
import json
import os
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "tip_odds.json")
SYD = dt.timezone(dt.timedelta(hours=11))   # only used for the "generated" stamp and which day is still running

# Time slots by the trip's scheduled start time at its first stop (minutes after midnight of the service day;
# trips after midnight run to 27:59 and belong to the evening slot). Keep in step with WINDOWS in assets/tip.js.
WINDOWS = [
    ("day", "Whole day", 0, 2880),
    ("am", "6–9am", 360, 540),
    ("mid", "9am–4pm", 540, 960),
    ("pm", "4–7pm", 960, 1140),
    ("eve", "After 7pm", 1140, 2880),
]
# Public holidays run Sunday timetables, so they're grouped with Sundays. Keep in step with HOLIDAYS in assets/tip.js.
HOLIDAYS = {"2026-12-25", "2026-12-26", "2026-12-28", "2027-01-01", "2027-01-26", "2027-03-26", "2027-03-27",
            "2027-03-28", "2027-03-29", "2027-04-25", "2027-06-14"}
SKIP_DAYS = {"2026-11-26"}   # part day, tracking started part-way through
MARGIN = 0.9                 # odds = MARGIN / chance, so points drift down a little over time (daily top-up evens it out)
HALF_LIFE = 5                # recent days count more: a day 5 same-kind days back counts half as much as the latest


def day_type(d):
    if d in HOLIDAYS:
        return "sun"
    wd = dt.date.fromisoformat(d).weekday()
    return "sat" if wd == 5 else "sun" if wd == 6 else "wk"


def mins(hhmm):
    h, m = hhmm.split(":")[:2]
    return int(h) * 60 + int(m)


def slots_of(m):
    return [w for w, _, a, b in WINDOWS if a <= m < b]


def wmedian(pairs):
    """Median of (value, weight) pairs."""
    pairs = sorted(pairs)
    half, run = sum(x for _, x in pairs) / 2, 0
    for v, x in pairs:
        run += x
        if run >= half:
            return v
    return pairs[-1][0] if pairs else 0


def odds(p):
    return round(min(15.0, max(1.05, MARGIN / p)), 2)


def main():
    now = dt.datetime.now(SYD)
    running = (now - dt.timedelta(hours=4)).date().isoformat()   # service day runs 4am to 4am
    tdir = os.path.join(DATA, "history", "trips")
    days = sorted(f[:10] for f in os.listdir(tdir) if f.endswith(".csv.gz"))
    days = [d for d in days if d not in SKIP_DAYS and d < running][-42:]   # last 6 weeks at most

    # cancelled trips per day, slot and route (same counting as the site: no school trips, reinstated not counted)
    cx = defaultdict(Counter)        # (day, slot) -> Counter(route)
    with open(os.path.join(DATA, "cancellations.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if r.get("school") or r.get("reinstated") or r["service_date"] not in days:
                continue
            for w in slots_of(mins(r["start_time"])):
                cx[(r["service_date"], w)][r["route"]] += 1

    # which routes run in each slot on each kind of day
    runs = defaultdict(Counter)      # (type, slot) -> Counter(route -> days with 1+ trip in the slot)
    ndays = Counter()
    for d in days:
        typ = day_type(d)
        ndays[typ] += 1
        seen = set()
        with gzip.open(os.path.join(tdir, d + ".csv.gz"), "rt", newline="") as f:
            for r in csv.DictReader(f):
                try:
                    m = mins(r["start"])
                except (KeyError, ValueError):
                    continue
                for w in slots_of(m):
                    seen.add((w, r["route"]))
        for w, rt in seen:
            runs[(typ, w)][rt] += 1

    types = {}
    for typ in ("wk", "sat", "sun"):
        tdays = [d for d in days if day_type(d) == typ]
        n = len(tdays)
        if not n:
            continue
        out = {"days": n, "from": tdays[0], "to": tdays[-1], "net": {}, "routes": {}}
        wt = {d: 0.5 ** ((n - 1 - i) / HALF_LIFE) for i, d in enumerate(tdays)}
        tw = sum(wt.values())
        for w, *_ in WINDOWS:
            counts = [(sum(cx[(d, w)].values()), wt[d]) for d in tdays]
            line = int(wmedian(counts)) + 0.5
            over = sum(x for c, x in counts if c > line)
            p = (over + 1) / (tw + 2)
            out["net"][w] = {"line": line, "over": odds(p), "under": odds(1 - p)}
            for rt, k in runs[(typ, w)].items():
                if k * 2 < n:          # only routes that run in this slot on most days of this kind
                    continue
                hit = sum(wt[d] for d in tdays if cx[(d, w)][rt] >= 1)
                p = (hit + 1) / (tw + 2)
                out["routes"].setdefault(rt, {})[w] = {"yes": odds(p), "no": odds(1 - p)}
        types[typ] = out

    res = {
        "generated": now.isoformat(timespec="seconds"),
        "note": "Odds for the Tip game on the site. Worked out from past days of the same kind (weekday, Saturday, Sunday or public holiday). Wheel Nuts are free points with no cash value.",
        "margin": MARGIN,
        "windows": [{"id": w, "label": lab, "from": a, "to": b} for w, lab, a, b in WINDOWS],
        "holidays": sorted(HOLIDAYS),
        "types": types,
    }
    with open(OUT, "w") as f:
        json.dump(res, f, ensure_ascii=False, separators=(",", ":"))
    print(f"tip_odds: {len(days)} days, " + ", ".join(f"{t} {v['days']}d/{len(v['routes'])} routes" for t, v in types.items()))


if __name__ == "__main__":
    main()
