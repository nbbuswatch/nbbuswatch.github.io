"""Weekly route report card (owner asked 26 Dec 2026).

Each Keolis Region 8 route gets a grade for each finished week (Monday to Sunday, Sydney dates), from the same
daily route totals the site already publishes (data/history/r8_routes_daily.csv). The grade uses the same bands
as the rating dial: the worse of % cancelled (1 / 3 / 6 / 10) and % on time (95 / 90 / 85 / 75).

    A Good, B Fair, C Poor, D Bad, F Extremely bad

Each route is compared with the week before only when the two weeks are alike: neither has a NSW public holiday,
and both are school weeks or both are school holiday weeks. Otherwise it says why it wasn't compared, so a
holiday week is never set against a normal one.

Grouped by route only: never a driver, a bus or a single run. No school runs (they aren't in the route totals),
no early running.

Writes data/report_card.json (only when it changes). The collect workflow runs it every cycle.
    python tools/report_card.py            -> write the file
    python tools/report_card.py --print    -> show the latest week, write nothing
"""
import csv
import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "data", "history", "r8_routes_daily.csv")
OUT = os.path.join(ROOT, "data", "report_card.json")
WEEKS_KEPT = 8
MIN_TRIPS = 20        # fewer timetabled trips than this in a week: too few to grade fairly
MIN_SEEN = 10         # on-time % needs at least this many trips seen running
SAME = 0.25           # score change smaller than this (a quarter of a band) counts as about the same

try:
    sys.path.insert(0, HERE)
    from card_styles import NSW_HOLIDAYS   # one list for the whole site
except Exception:   # card_styles needs Pillow; fall back to a copy
    NSW_HOLIDAYS = {
        "2026-12-25": "CHRISTMAS DAY", "2026-12-26": "BOXING DAY", "2026-12-28": "PUBLIC HOLIDAY",
        "2027-01-01": "NEW YEAR'S DAY", "2027-01-26": "AUSTRALIA DAY", "2027-03-26": "GOOD FRIDAY",
        "2027-03-27": "EASTER SATURDAY", "2027-03-28": "EASTER SUNDAY", "2027-03-29": "EASTER MONDAY",
        "2027-04-25": "ANZAC DAY", "2027-04-26": "PUBLIC HOLIDAY", "2027-06-14": "PUBLIC HOLIDAY",
        "2027-10-04": "PUBLIC HOLIDAY", "2027-12-25": "CHRISTMAS DAY", "2027-12-26": "BOXING DAY",
        "2027-12-27": "PUBLIC HOLIDAY", "2027-12-28": "PUBLIC HOLIDAY",
    }

# NSW public schools, Eastern division: first and last day off. Keep in step with SCHOOL_HOLS in index.html.
SCHOOL_HOLS = [
    ("2026-12-18", "2027-02-02"),
    ("2027-04-10", "2027-04-28"),
    ("2027-07-03", "2027-07-19"),
    ("2027-09-25", "2027-10-10"),
]

BANDS = [("A", "Good"), ("B", "Fair"), ("C", "Poor"), ("D", "Bad"), ("F", "Extremely bad")]
CXL_STEPS = [1, 3, 6, 10]
OTR_STEPS = [95, 90, 85, 75]
HOL_NAMES = {"PUBLIC HOLIDAY": "a public holiday"}


def _pos(v, steps, up):
    """Same as dialScore in index.html: band index plus how far through the band, 0 to 4.97."""
    v = round(v, 1)
    e = [0 if up else 100, *steps, 20 if up else 50]
    for i in range(5):
        lo, hi = e[i], e[i + 1]
        if (v <= hi) if up else (v >= hi):
            return i + min((v - lo) / (hi - lo), 0.999)
    return 4.97


def score(cxl, otr):
    a = _pos(cxl, CXL_STEPS, True)
    b = 0 if otr is None else _pos(otr, OTR_STEPS, False)
    return max(0.0, min(4.97, max(a, b))), ("otr" if b > a else "cxl")


def school_off(d):
    s = d.isoformat()
    return any(a <= s <= b for a, b in SCHOOL_HOLS)


def week_kind(mon):
    days = [mon + dt.timedelta(i) for i in range(7)]
    hols = [NSW_HOLIDAYS[d.isoformat()] for d in days if d.isoformat() in NSW_HOLIDAYS]
    off = sum(1 for d in days[:5] if school_off(d))
    return {"public_holidays": [h.title() if h not in HOL_NAMES else HOL_NAMES[h] for h in hols],
            "school_holidays": off >= 3, "school_days_off": off}


def _hol_words(names):
    names = list(dict.fromkeys(names))
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def build(today=None):
    today = today or dt.datetime.now(ZoneInfo("Australia/Sydney")).date()
    rows = list(csv.DictReader(open(SRC, newline="")))
    if not rows:
        return None
    first = min(dt.date.fromisoformat(r["date"]) for r in rows)
    last_mon = today - dt.timedelta(days=today.weekday() + 7)       # Monday of the last finished week
    first_mon = first + dt.timedelta(days=(7 - first.weekday()) % 7)  # first full week of data
    mons = []
    m = last_mon
    while m >= first_mon and len(mons) < WEEKS_KEPT + 1:
        mons.append(m)
        m -= dt.timedelta(days=7)
    mons.reverse()
    if not mons:
        return None

    tot = {}
    for r in rows:
        d = dt.date.fromisoformat(r["date"])
        mon = d - dt.timedelta(days=d.weekday())
        if mon not in mons:
            continue
        t = tot.setdefault((mon, r["route"]), [0, 0, 0, 0])
        for i, k in enumerate(("scheduled", "cancelled", "observed", "ontime")):
            try:
                t[i] += int(float(r[k] or 0))
            except ValueError:
                pass

    def grade(mon, route):
        s, c, o, ot = tot.get((mon, route), (0, 0, 0, 0))
        if s < MIN_TRIPS:
            return None
        cxl = 100 * c / s
        otr = 100 * ot / o if o >= MIN_SEEN else None
        sc, by = score(cxl, otr)
        letter, word = BANDS[int(sc)]
        return {"grade": letter, "band": word, "score": round(sc, 2), "set_by": by,
                "scheduled": s, "cancelled": c, "cancel_pct": round(cxl, 1),
                "observed": o, "ontime_pct": None if otr is None else round(otr, 1)}

    weeks = []
    for i, mon in enumerate(mons):
        if i == 0 and len(mons) > WEEKS_KEPT:
            continue   # only there as the week before the oldest one kept
        kind = week_kind(mon)
        prev = mons[i - 1] if i else None
        pkind = week_kind(prev) if prev else None
        reason = None
        if not prev:
            reason = "No earlier full week to compare with."
        elif kind["public_holidays"]:
            reason = f"Not compared: this week had {_hol_words(kind['public_holidays'])}, so fewer buses ran."
        elif pkind["public_holidays"]:
            reason = f"Not compared: the week before had {_hol_words(pkind['public_holidays'])}."
        elif kind["school_holidays"] != pkind["school_holidays"]:
            reason = ("Not compared: school holidays started this week." if kind["school_holidays"]
                      else "Not compared: school went back this week.")
        routes = []
        for rt in sorted({k[1] for k in tot if k[0] == mon}):
            g = grade(mon, rt)
            if not g:
                continue
            p = grade(prev, rt) if prev and not reason else None
            if p:
                diff = g["score"] - p["score"]
                if g["grade"] != p["grade"]:   # a new grade always reads as better or worse
                    g["change"] = "better" if diff < 0 else "worse"
                else:
                    g["change"] = "better" if diff <= -SAME else "worse" if diff >= SAME else "same"
                g["prev"] = {k: p[k] for k in ("grade", "band", "cancel_pct", "ontime_pct")}
            else:
                g["change"] = None
            routes.append({"route": rt, **g})
        routes.sort(key=lambda x: (-x["score"], -x["cancel_pct"], x["route"]))
        few = sorted(rt for (m2, rt) in tot if m2 == mon and not grade(mon, rt))
        weeks.append({"from": mon.isoformat(), "to": (mon + dt.timedelta(days=6)).isoformat(),
                      **kind, "compare_note": reason, "routes": routes, "too_few_trips": few})
    weeks.reverse()   # newest first
    return {"note": "Grades: worse of % cancelled (A up to 1%, B up to 3%, C up to 6%, D up to 10%, F over 10%) "
                    "and % on time (A 95%+, B 90%+, C 85%+, D 75%+, F under 75%). Finished weeks, Monday to Sunday.",
            "weeks": weeks}


def main():
    data = build()
    if data is None:
        print("report card: no full week of data yet")
        return
    if "--print" in sys.argv:
        w = data["weeks"][0]
        print(w["from"], "to", w["to"], "|", w["compare_note"] or "compared with the week before")
        for r in w["routes"]:
            print(f"{r['route']:>5} {r['grade']} {r['cancel_pct']:5.1f}% cxl {str(r['ontime_pct']):>5}% on time  {r['change']}")
        return
    new = json.dumps(data, separators=(",", ":"), sort_keys=True)
    try:
        old = open(OUT).read()
    except OSError:
        old = ""
    if new != old:
        with open(OUT, "w") as f:
            f.write(new)
        print("report card: updated")


if __name__ == "__main__":
    main()
