"""Saturday 10am rotation posts (owner's OK 25 Dec 2026). Replaces the weekly Saturday time-lapse:

  Sat 26 Dec 2026  Suburb showdown (first one, owner's call, even though it's the last Saturday of December)
  then, in turn    Route of the week -> Keolis vs CDC -> Suburb showdown -> ...
  from Jan 2027    the last Saturday of each month is the 24h time-lapse instead (tools/manual/timelapse.py),
                   and the rotation carries on from where it left off the Saturday after.

Each post is a ticket card (1080x1350, same look as the hand-made cards) turned into a 14 s Reel with one of
our own soft tracks: the rows fade in one by one, then the finished card holds. Since 26 Dec 2026 (Meta's
creator tool said the first second was nearly blank) frame 0 already shows the answer: a big headline above
the ticket, and the rows that carry it (worst in red, best in green) are on screen from the start. Figures cover the 7 days to
yesterday (Sat to Fri), compared with the 7 days before that. Only grouped figures: never a driver, a bus or a
single run, no school runs, no early running.

  python tools/saturday_posts.py kinds 2026-12-26 10          -> which post goes out each Saturday
  python tools/saturday_posts.py preview showdown 2026-12-26 OUTDIR   -> dry run: card, Reel, caption (no posting)
"""
import csv
import datetime as dt
import gzip
import os
import random
import subprocess
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_styles  # noqa: E402
from card_styles import F, fit, card, bus, mix, NAVY, GREY, TICKET  # noqa: E402
from card_styles import cxl_colour as _band  # noqa: E402

# same bands as the rating dial, with the yellow and green darkened so they read on the cream ticket
_DARK = {"#2e9e3e": "#1e8e3e", "#f2c200": "#b07d00", "#f08a00": "#d96a00"}


RED = card_styles.RATINGS[3][1]   # worst on the Saturday videos (26 Dec 2026)
GREEN = _DARK["#2e9e3e"]          # best


def cxl_colour(c, s):
    v = _band(c, s)
    return _DARK.get(v, v)

DATA = os.path.join(HERE, "..", "data")
SITE = "https://nbbuswatch.github.io/"
DATA_START = dt.date(2026, 11, 27)
ANCHOR = dt.date(2026, 12, 26)          # first rotation post
TIMELAPSE_FROM = dt.date(2027, 1, 1)    # last-Saturday time-lapse starts in January (26 Dec is the showdown)
ROTATION = ["showdown", "route", "cdc"]
NAMES = {"showdown": "Suburb showdown", "route": "Route of the week", "cdc": "Keolis vs CDC", "timelapse": "24h time-lapse"}
FOLLOW = "👍 Follow for next Saturday's bus check 🚌"
W, H = 1080, 1350


# ---------------------------------------------------------------- which post, which Saturday
def last_saturday(d):
    return (d + dt.timedelta(days=7)).month != d.month


def is_timelapse_day(d):
    return d >= TIMELAPSE_FROM and last_saturday(d)


def kind_for(d):
    """What goes out on Saturday d: 'timelapse', 'showdown', 'route' or 'cdc'. None if d isn't a Saturday."""
    if d.weekday() != 5:
        return None
    if d < ANCHOR:
        return "timelapse"
    if is_timelapse_day(d):
        return "timelapse"
    k, x = 0, ANCHOR
    while x < d:
        if not is_timelapse_day(x):
            k += 1
        x += dt.timedelta(days=7)
    return ROTATION[k % len(ROTATION)]


# ---------------------------------------------------------------- figures
def n(v):
    try:
        return int(float(v or 0))
    except ValueError:
        return 0


def rows(path):
    with open(os.path.join(DATA, path), newline="") as fh:
        return list(csv.DictReader(fh))


def one_in(c, s):
    return f"1 in {round(s / c):,}" if c else "none"


def weeks(d):
    """(this week, week before) as sets of ISO dates: the 7 days to the day before d, and the 7 before that."""
    this = [d - dt.timedelta(days=i) for i in range(7, 0, -1)]
    prev = [x - dt.timedelta(days=7) for x in this]
    keep = lambda xs: {x.isoformat() for x in xs if x >= DATA_START}
    return keep(this), keep(prev), this[0], this[-1]


def span(a, b):
    if a.month == b.month:
        return f"{a.strftime('%a')} {a.day} – {b.strftime('%a')} {b.day} {b.strftime('%b')}"
    return f"{a.strftime('%a')} {a.day} {a.strftime('%b')} – {b.strftime('%a')} {b.day} {b.strftime('%b')}"


def hol_note(a, b):
    """' · includes Christmas Day' when the week has a NSW public holiday (fewer buses, quieter roads), so readers
    don't compare it straight with an ordinary week (25 Dec 2026)."""
    days = [a + dt.timedelta(days=i) for i in range((b - a).days + 1)]
    names = [card_styles.NSW_HOLIDAYS[x.isoformat()] for x in days if x.isoformat() in card_styles.NSW_HOLIDAYS]
    if not names:
        return ""
    if len(names) == 1 and names[0] != "PUBLIC HOLIDAY":
        nm = names[0].title().replace("'S", "'s")
        return f" · includes {nm}"
    return " · includes public holidays" if len(names) > 1 else " · includes a public holiday"


def tot(rs):
    rs = list(rs)
    return sum(n(r["scheduled"]) for r in rs), sum(n(r["cancelled"]) for r in rs)


def area_list():
    import group_posts
    out = []
    for g in group_posts.GROUPS:
        if not g.get("routes"):
            continue
        out.append((g.get("tname") or g["area"], g["group"], set(g["routes"])))
    return out


def showdown_figures(d):
    this, prev, a, b = weeks(d)
    rr = rows("history/r8_routes_daily.csv")
    out = []
    for name, long, rs in area_list():
        s, c = tot(r for r in rr if r["date"] in this and r["route"] in rs)
        ps, pc = tot(r for r in rr if r["date"] in prev and r["route"] in rs)
        if s:
            out.append({"area": name, "long": long, "scheduled": s, "cancelled": c, "prev_scheduled": ps, "prev_cancelled": pc})
    if len(out) < 3:
        raise SystemExit("showdown: not enough figures for last week yet")
    out.sort(key=lambda x: (-x["cancelled"] / x["scheduled"], -x["cancelled"]))
    daily = rows("history/r8_daily.csv")
    s, c = tot(r for r in daily if r["date"] in this)
    return {"kind": "showdown", "from": a.isoformat(), "to": b.isoformat(), "areas": out,
            "network": {"scheduled": s, "cancelled": c}}


def _trips(day):
    p = os.path.join(DATA, "history", "trips", f"{day}.csv.gz")
    if not os.path.exists(p):
        return []
    with gzip.open(p, "rt", newline="") as fh:
        return list(csv.DictReader(fh))


def route_figures(d, min_trips=100):
    this, prev, a, b = weeks(d)
    rr = rows("history/r8_routes_daily.csv")
    per = {}
    for r in rr:
        if r["date"] in this:
            t = per.setdefault(r["route"], [0, 0])
            t[0] += n(r["scheduled"]); t[1] += n(r["cancelled"])
    pool = [(rt, s, c) for rt, (s, c) in per.items() if s >= min_trips and c >= 3]
    if not pool:
        pool = [(rt, s, c) for rt, (s, c) in per.items() if c]
    if not pool:
        raise SystemExit("route: no cancellations last week")
    rt, s, c = max(pool, key=lambda x: (x[2] / x[1], x[2]))
    ps, pc = tot(r for r in rr if r["date"] in prev and r["route"] == rt)
    by_day = {r["date"]: n(r["cancelled"]) for r in rr if r["date"] in this and r["route"] == rt}
    worst_day = max(sorted(by_day), key=lambda k: by_day[k]) if by_day else None
    hours, heads, counted = Counter(), Counter(), 0
    for day in sorted(this):
        for t in _trips(day):
            if t.get("route") != rt:
                continue
            heads[(t.get("headsign") or "").strip()] += 1
            if t.get("cancelled") == "1":
                counted += 1
                try:
                    h = int((t.get("start") or "")[:2])
                except ValueError:
                    continue
                hours["night" if h < 5 or h >= 24 else h] += 1
    ends = [h for h, _ in heads.most_common(2) if h]
    daily = rows("history/r8_daily.csv")
    ns, nc = tot(r for r in daily if r["date"] in this)
    return {"kind": "route", "from": a.isoformat(), "to": b.isoformat(), "route": rt, "scheduled": s, "cancelled": c,
            "prev_scheduled": ps, "prev_cancelled": pc, "worst_day": worst_day,
            "worst_day_cancelled": by_day.get(worst_day, 0), "hours": {str(k): v for k, v in hours.items()},
            "hours_total": counted, "ends": ends, "network": {"scheduled": ns, "cancelled": nc}}


def _cdc_route_count():
    try:
        import json
        with open(os.path.join(DATA, "cdc.json")) as fh:
            return len(json.load(fh).get("routes") or []) or 16
    except (OSError, ValueError):
        return 16


def cdc_figures(d):
    """Keolis Region 8 against CDC's routes through the Northern Beaches only (Trappy asked 29 Dec 2026), the same
    16 or so routes the site counts. Until then the CDC side was all of Region 14."""
    this, prev, a, b = weeks(d)
    reg = rows("history/regions_daily.csv")
    nb = rows("history/cdc_nb_daily.csv")
    keys = ("scheduled", "cancelled", "observed", "late", "ontime")

    def total(rs):
        rs = list(rs)
        o = {k: sum(n(r[k]) for r in rs) for k in keys}
        o["days"] = len(rs)
        return o

    def region(code, days):
        return total(r for r in reg if r["code"] == code and r["date"] in days)

    def beaches(days):
        return total(r for r in nb if r["date"] in days)
    k, c = region("GSBC008", this), beaches(this)
    if k["days"] < 7 or c["days"] < 7:
        raise SystemExit("cdc: last week isn't complete for both yet")
    return {"kind": "cdc", "from": a.isoformat(), "to": b.isoformat(), "keolis": k, "cdc": c,
            "cdc_routes": _cdc_route_count(), "keolis_prev": region("GSBC008", prev), "cdc_prev": beaches(prev)}


def figures(kind, d):
    return {"showdown": showdown_figures, "route": route_figures, "cdc": cdc_figures}[kind](d)


# ---------------------------------------------------------------- the card, drawn in blocks so the Reel can reveal them
class Card:
    def __init__(self, title, sub, t=None):
        self.t = t or TICKET[0]
        self.x0, self.y0, self.x1, self.y1 = 60, 50, 1020, 1205
        self.blocks = []   # (y_top, y_bottom, draw(dr, im))
        self.instant = set()   # blocks shown from frame 0 of the Reel (the answer), the rest fade in
        self.headline = None   # (big line, colour, second line) above the ticket on the Reel
        self.title, self.sub = title, sub
        self.y = self.y0 + 345

    def base(self):
        t = self.t
        im = Image.new("RGBA", (W, H), t["bg"])
        dr = ImageDraw.Draw(im)
        for y in range(0, W + H, 60):
            dr.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
        x0, y0, x1, y1 = self.x0, self.y0, self.x1, self.y1
        dr = card(im, (x0, y0, x1, y1), 36, t["paper"], 22, 10, 60)
        dr.rounded_rectangle((x0, y0, x1, y0 + 110), 36, fill=t["acc"])
        dr.rectangle((x0, y0 + 60, x1, y0 + 110), fill=t["acc"])
        bus(dr, x0 + 45, y0 + 33, 30, "white", t["acc"], "white", None)
        dr.text((x0 + 130, y0 + 55), "NORTHERN BEACHES BUSES", font=F(38, "Black"), fill="white", anchor="lm")
        dr.text((540, y0 + 185), self.title, font=fit(dr, self.title, "Black", 60, 880), fill=NAVY, anchor="mm")
        dr.text((540, y0 + 250), self.sub, font=fit(dr, self.sub, "SemiBold", 32, 880), fill=GREY, anchor="mm")
        dr.line((x0 + 50, y0 + 295, x1 - 50, y0 + 295), fill=mix(t["paper"], NAVY, .15), width=3)
        dr.text((540, 1245), self.foot, font=fit(dr, self.foot, "SemiBold", 26, 980), fill=t["foot"], anchor="mm")
        dr.text((540, 1295), "nbbuswatch.github.io", font=F(34, "Black"), fill=NAVY, anchor="mm")
        return im

    foot = "Northern Beaches bus network (Keolis Region 8) · School & charter excluded · Data: TfNSW"

    def add(self, height, fn):
        top = self.y - 38
        self.blocks.append((top, top + height, fn, self.y))
        self.y += height

    def row(self, label, value, colour=NAVY, size=44, note=None, line_after=False, label_size=30, label_col=None,
            note_size=28, instant=False):
        x0, x1, t = self.x0, self.x1, self.t
        big = max(0, size - 44)   # extra room for the bigger worst / best rows

        def fn(dr, im, y):
            vf = fit(dr, value, "Black", size, 560)
            room = (x1 - x0 - 100) - dr.textlength(value, font=vf) - 30
            dr.text((x0 + 50, y), label, font=fit(dr, label, "Bold", label_size, min(430, room)), fill=label_col or t["muted"],
                    anchor="lm")
            dr.text((x1 - 50, y), value, font=vf, fill=colour, anchor="rm")
            if note:
                dr.text((x1 - 50, y + 38 + big // 2), note, font=fit(dr, note, "SemiBold", note_size, 560), fill=GREY, anchor="rm")
            if line_after:
                yy = y + (76 if note else 50) + big
                dr.line((x0 + 50, yy, x1 - 50, yy), fill=mix(t["paper"], NAVY, .15), width=3)
        if instant:
            self.instant.add(len(self.blocks))
        self.add((90 if note else 76) + (14 if line_after else 0) + big, fn)

    def draw(self, upto=None, progress=None):
        """upto: draw every block (None) or the first `upto`. progress: list of 0..1 per block (fade + slide)."""
        im = self.base()
        free = (self.y1 - 30) - (self.blocks[-1][1] if self.blocks else self.y1)
        gap = max(0, min(36, free / max(1, len(self.blocks))))   # spread the rows over any empty space
        for i, (top, bot, fn, y) in enumerate(self.blocks):
            y = int(y + gap * i)
            p = 1.0 if progress is None or i in self.instant else progress[i]
            if upto is not None and i >= upto or p <= 0:
                continue
            if p >= 1:
                fn(ImageDraw.Draw(im), im, y)
                continue
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            fn(ImageDraw.Draw(layer), layer, y + int(24 * (1 - p)))
            a = layer.split()[3].point(lambda v: int(v * p))
            layer.putalpha(a)
            im.alpha_composite(layer)
        return im


from PIL import Image, ImageDraw  # noqa: E402


def _ref_row(c, ref):
    c.row("REF", ref or "BW-DRYRUN", c.t["muted"], 34)


def card_showdown(f, ref):
    a, b = dt.date.fromisoformat(f["from"]), dt.date.fromisoformat(f["to"])
    c = Card("Suburb showdown", f"Bus cancellations, worst to best · {span(a, b)}{hol_note(a, b)}")
    A = f["areas"]
    for i, x in enumerate(A, 1):
        note = f"cancelled · about {one_in(x['cancelled'], x['scheduled'])}"
        if x["prev_scheduled"]:
            note += f" · week before {one_in(x['prev_cancelled'], x['prev_scheduled'])}"
        lab, val = f"{i}. {x['long'].upper()}", f"{x['cancelled']:,} of {x['scheduled']:,}"
        if i in (1, len(A)):   # 26 Dec 2026: worst in red, best in green, both big and on screen from frame 0
            col = RED if i == 1 else GREEN
            c.row(lab, val, col, 56, note, label_size=34, label_col=col, note_size=30, instant=True)
        else:                  # the middle rows go smaller and fade in
            c.row(lab, val, cxl_colour(x["cancelled"], x["scheduled"]), 34, note, label_size=26, note_size=24)
    w = A[0]
    c.headline = (f"{w['area']} came last", RED,
                  f"{w['cancelled']:,} cancelled (about {one_in(w['cancelled'], w['scheduled'])} trips)")
    c.y += 4
    nw = f["network"]
    c.row("WHOLE NETWORK", f"{nw['cancelled']:,} of {nw['scheduled']:,} · {one_in(nw['cancelled'], nw['scheduled'])}", GREY, 36)
    _ref_row(c, ref)
    return c


def _hour_label(k):
    if k == "night":
        return "night"
    h = int(k)
    return f"{h % 12 or 12}{'am' if h < 12 else 'pm'}"


def card_route(f, ref):
    a, b = dt.date.fromisoformat(f["from"]), dt.date.fromisoformat(f["to"])
    ends = " and ".join(sorted(f["ends"][:2]))
    c = Card(f"Route of the week: {f['route']}", (f"{ends} · {span(a, b)}" if ends else span(a, b)) + hol_note(a, b))
    c.row("CANCELLED", f"{f['cancelled']:,} of {f['scheduled']:,} trips", cxl_colour(f["cancelled"], f["scheduled"]), 52,
          f"about {one_in(f['cancelled'], f['scheduled'])} trips", instant=True)
    c.headline = (f"Worst route: {f['route']}", RED,
                  f"{f['cancelled']:,} cancelled (about {one_in(f['cancelled'], f['scheduled'])} trips)")
    if f["prev_scheduled"]:
        c.row("WEEK BEFORE", f"{f['prev_cancelled']:,} of {f['prev_scheduled']:,} · {one_in(f['prev_cancelled'], f['prev_scheduled'])}",
              cxl_colour(f["prev_cancelled"], f["prev_scheduled"]), 38)
    if f["worst_day"]:
        wd = dt.date.fromisoformat(f["worst_day"])
        c.row("WORST DAY", f"{wd.strftime('%a')} {wd.day} {wd.strftime('%b')} · {f['worst_day_cancelled']} cancelled", NAVY, 38,
              line_after=True)
    # hourly chart: cancellations by the hour each trip was due to leave its first stop
    keys = [str(h) for h in range(5, 24)] + ["night"]
    vals = [f["hours"].get(k, 0) for k in keys]
    top = max(vals) or 1
    x0, x1, t = c.x0, c.x1, c.t
    col = cxl_colour(f["cancelled"], f["scheduled"])

    def chart(dr, im, y):
        dr.text((x0 + 50, y), "CANCELLED, BY HOUR DUE", font=F(30, "Bold"), fill=t["muted"], anchor="lm")
        base, hmax, left, right = y + 270, 200, x0 + 60, x1 - 60
        bw = (right - left) / len(keys)
        dr.line((left, base, right, base), fill=mix(t["paper"], NAVY, .25), width=3)
        for i, (k, v) in enumerate(zip(keys, vals)):
            bx = left + i * bw
            if v:
                hh = max(6, hmax * v / top)
                dr.rounded_rectangle((bx + 5, base - hh, bx + bw - 5, base), 6, fill=col)
                dr.text((bx + bw / 2, base - hh - 18), str(v), font=F(22, "Bold"), fill=NAVY, anchor="mm")
            if k in ("6", "9", "12", "15", "18", "21", "night"):
                dr.text((bx + bw / 2, base + 24), _hour_label(k), font=F(22, "SemiBold"), fill=GREY, anchor="mm")
    c.add(372, chart)
    nw = f["network"]
    c.row("WHOLE NETWORK", f"{one_in(nw['cancelled'], nw['scheduled'])} trips cancelled", GREY, 36)
    _ref_row(c, ref)
    return c


def card_cdc(f, ref):
    a, b = dt.date.fromisoformat(f["from"]), dt.date.fromisoformat(f["to"])
    c = Card("Keolis vs CDC", f"Same week, same counting · {span(a, b)}{hol_note(a, b)}")
    c.foot = f"Keolis Region 8 & CDC's {f.get('cdc_routes', 16)} Beaches routes · School & charter excluded · Data: TfNSW"
    k, d = f["keolis"], f["cdc"]
    x0, x1, t = c.x0, c.x1, c.t
    cx = (x0 + 450, x1 - 160)   # centre of the two value columns

    def heads(dr, im, y):
        for x, name, sub in ((cx[0], "KEOLIS", "Region 8 · Beaches"), (cx[1], "CDC", f"{f.get('cdc_routes', 16)} Beaches routes")):
            dr.text((x, y), name, font=F(40, "Black"), fill=NAVY, anchor="mm")
            dr.text((x, y + 40), sub, font=F(24, "SemiBold"), fill=GREY, anchor="mm")
        dr.line((x0 + 50, y + 78, x1 - 50, y + 78), fill=mix(t["paper"], NAVY, .15), width=3)
    c.add(110, heads)

    c.instant.add(0)   # the two company names are there from frame 0

    def pair(label, vk, vc, ck=NAVY, cc=NAVY, size=40, instant=False):
        def fn(dr, im, y):
            dr.text((x0 + 50, y), label, font=fit(dr, label, "Bold", 28, 300), fill=t["muted"], anchor="lm")
            dr.text((cx[0], y), vk, font=fit(dr, vk, "Black", size, 300), fill=ck, anchor="mm")
            dr.text((cx[1], y), vc, font=fit(dr, vc, "Black", size, 300), fill=cc, anchor="mm")
        if instant:
            c.instant.add(len(c.blocks))
        c.add(84 + max(0, size - 40), fn)
    pair("TRIPS", f"{k['scheduled']:,}", f"{d['scheduled']:,}")
    # 26 Dec 2026: the answer (cancelled, share) is big and on screen from frame 0; worse company red, better green
    rk, rc = k["cancelled"] / max(1, k["scheduled"]), d["cancelled"] / max(1, d["scheduled"])
    ck, cc = (RED, GREEN) if rk > rc else (GREEN, RED) if rc > rk else (NAVY, NAVY)
    pair("CANCELLED", f"{k['cancelled']:,}", f"{d['cancelled']:,}", ck, cc, 50, instant=True)
    pair("SHARE", one_in(k["cancelled"], k["scheduled"]), one_in(d["cancelled"], d["scheduled"]), ck, cc, 46, instant=True)
    c.headline = (f"Keolis {one_in(k['cancelled'], k['scheduled'])}, CDC {one_in(d['cancelled'], d['scheduled'])}", NAVY,
                  "trips cancelled last week, same counting")
    pk = round(100 * k["ontime"] / k["observed"]) if k["observed"] else 0
    pc = round(100 * d["ontime"] / d["observed"]) if d["observed"] else 0
    pair("ON TIME", f"{pk}%", f"{pc}%")
    kp, dp = f["keolis_prev"], f["cdc_prev"]
    if kp["days"] == 7 and dp["days"] == 7:
        pair("WEEK BEFORE", one_in(kp["cancelled"], kp["scheduled"]), one_in(dp["cancelled"], dp["scheduled"]), GREY, GREY, 32)
    _ref_row(c, ref)
    return c


CARDS = {"showdown": card_showdown, "route": card_route, "cdc": card_cdc}


# ---------------------------------------------------------------- captions (random hook each time, 400-char rule)
def caption(f, rnd=random):
    if f["kind"] == "showdown":
        A = f["areas"]
        worst, best = A[0], A[-1]
        hook = rnd.choice([
            "🏆 Suburb showdown: whose buses had the roughest week?",
            "📍 Which suburb copped the most bus cancellations this week?",
            f"🥊 {worst['area']} vs {best['area']} and the rest: whose buses let them down?",
            "🗺️ Suburb by suburb: where did the buses fall over this week?",
        ])
        body = (f"{worst['area']} came last: {worst['cancelled']:,} of {worst['scheduled']:,} trips cancelled "
                f"({one_in(worst['cancelled'], worst['scheduled'])}). {best['area']} did best "
                f"({one_in(best['cancelled'], best['scheduled'])}).")
        q = rnd.choice(["💬 Does that match your week? Tag a local 👇", "💬 Is your suburb's spot fair? Tell us 👇"])
    elif f["kind"] == "route":
        r = f["route"]
        hook = rnd.choice([
            f"🚌 Route of the week: the {r}, for the wrong reasons",
            f"📉 This week's worst Beaches route: the {r}",
            f"🔦 Spotlight on the {r} this week",
        ])
        body = f"{f['cancelled']:,} of {f['scheduled']:,} trips cancelled, about {one_in(f['cancelled'], f['scheduled'])}"
        if f["prev_scheduled"]:
            body += f" (week before: {one_in(f['prev_cancelled'], f['prev_scheduled'])})"
        body += "."
        q = rnd.choice([f"💬 Ride the {r}? How was your week? 👇", f"💬 Were you waiting on a {r} this week? 👇"])
    else:
        k, d = f["keolis"], f["cdc"]
        hook = rnd.choice([
            "⚖️ Same week, two bus companies",
            "🚍 Keolis vs CDC: how did the week compare?",
            "🔍 Next door neighbours, very different weeks",
        ])
        body = (f"Keolis (Beaches, Region 8): {one_in(k['cancelled'], k['scheduled'])} trips cancelled. "
                f"CDC's Beaches routes: {one_in(d['cancelled'], d['scheduled'])}. Same data, same counting.")
        q = rnd.choice(["💬 Ride both? Noticed the difference? 👇", "💬 What would it take to match? Tell us 👇"])
    return "\n".join([hook, "", body, "", q, "", f"👉 Live times, every route: {SITE}", FOLLOW])


# ---------------------------------------------------------------- Reel
def make_reel(c, out_mp4, seconds=14, fps=24, banner=""):
    """Card on a 1080x1920 canvas; each block fades/slides in, then the finished card holds."""
    RW, RH, top = 1080, 1920, 300
    t = c.t
    bg = Image.new("RGB", (RW, RH), t["bg"])
    d = ImageDraw.Draw(bg)
    for y in range(0, RW + RH, 60):
        d.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
    if c.headline:   # 26 Dec 2026: the answer in big type from frame 0, no blank opening
        big, col, small = c.headline
        lab = f"{banner} · Saturday bus check".upper() if banner else "SATURDAY BUS CHECK"
        d.text((540, 62), lab, font=fit(d, lab, "Bold", 30, 980), fill=t["foot"], anchor="mm")
        d.text((540, 150), big, font=fit(d, big, "Black", 96, 1000), fill=col, anchor="mm")
        d.text((540, 243), small, font=fit(d, small, "ExtraBold", 50, 1000), fill=NAVY, anchor="mm")
    elif banner:
        d.text((540, 185), banner.upper(), font=fit(d, banner.upper(), "Black", 64, 980), fill=NAVY, anchor="mm")
        d.text((540, 250), "Saturday bus check", font=F(36, "Bold"), fill=t["foot"], anchor="mm")
    nb = len(c.blocks)
    start, step, fade = 0.4, 0.32, 0.45   # the answer is already up, so the rest can start sooner
    exe = card_styles._ffmpeg() or "ffmpeg"
    cmd = [exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RW}x{RH}", "-r", str(fps),
           "-i", "-", *card_styles._music_input(), "-map", "0:v", "-map", "1:a", "-t", str(seconds),
           "-af", f"afade=t=in:st=0:d=0.6,afade=t=out:st={seconds - 1.5:.1f}:d=1.5",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out_mp4]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last_key, last_bytes = None, None
    for i in range(int(seconds * fps)):
        s = i / fps
        prog = tuple(round(min(1.0, max(0.0, (s - start - j * step) / fade)), 2) for j in range(nb))
        if prog != last_key:
            frame = bg.copy()
            frame.paste(c.draw(progress=list(prog)).convert("RGB"), (0, top))
            last_key, last_bytes = prog, frame.tobytes()
        p.stdin.write(last_bytes)
    p.stdin.close()
    p.wait(timeout=600)
    if p.returncode != 0 or not os.path.exists(out_mp4):
        return None
    cover = out_mp4[:-4] + "_cover.png"
    frame = bg.copy()
    frame.paste(c.draw().convert("RGB"), (0, top))
    frame.save(cover)
    return cover


def fitted_caption(f, ref, hashtags, cap=400, tries=30):
    """A random caption whose finished text (with ref + hashtags) fits the 400-char rule without trimming."""
    import caption_fit
    best = None
    for _ in range(tries):
        t = caption(f)
        full = f"{t}\n🧾 Ref {ref}\n\n{hashtags}"
        if caption_fit.clen(full) <= cap:
            return t
        best = t if best is None or len(t) < len(best) else best
    return best


def build(kind, d, ref, outdir, video=True):
    """Everything for one Saturday post: figures, card PNG, Reel MP4 + cover, caption (without hashtags/ref)."""
    f = figures(kind, d)
    c = CARDS[kind](f, ref)
    os.makedirs(outdir, exist_ok=True)
    png = os.path.join(outdir, f"saturday_{kind}.png")
    c.draw().convert("RGB").save(png)
    mp4 = cover = None
    if video:
        mp4 = os.path.join(outdir, f"saturday_{kind}.mp4")
        cover = make_reel(c, mp4, banner=NAMES[kind])
        if not cover:
            mp4 = None
    import post_social
    text = fitted_caption(f, ref, post_social.HASHTAGS["saturday"])
    return {"kind": kind, "figures": f, "png": png, "mp4": mp4, "cover": cover, "text": text}


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "kinds":
        d = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else ANCHOR
        for i in range(int(sys.argv[3]) if len(sys.argv) > 3 else 12):
            x = d + dt.timedelta(days=7 * i)
            print(x.strftime("%a %d %b %Y"), NAMES[kind_for(x)])
    elif len(sys.argv) >= 5 and sys.argv[1] == "preview":
        kind, d, out = sys.argv[2], dt.date.fromisoformat(sys.argv[3]), sys.argv[4]
        sys.path.insert(0, HERE)
        import post_social
        P = build(kind, d, "BW-PREVIEW", out)
        text = post_social.with_hashtags(P["text"], "saturday", 0, "BW-PREVIEW")
        with open(os.path.join(out, f"saturday_{kind}.txt"), "w") as fh:
            fh.write(text)
        print(text, "\n---", post_social.caption_fit.clen(text), "chars", P["mp4"])
    else:
        print(__doc__)
