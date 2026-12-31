"""Daily Facebook GROUP posts for Northern Beaches Bus Watch (added 11 Dec 2026, owner's request).

Every morning (9am, called from post_social.py auto) this makes one card + one pastable post for each local
group, from YESTERDAY's whole-day figures for that area's Keolis Region 8 routes, then emails them all to the
Bus Watch inbox so they can be pasted into the groups by hand. Nothing is posted automatically.
On Mondays the set is LAST WEEK's roundup (Mon to Sun) instead (15 Dec 2026). North Sydney added 15 Dec 2026.
From 25 Dec 2026 (owner's request) group posts are made on Mon, Wed and Fri only: Monday is the weekly roundup,
Wednesday covers Mon and Tue, Friday covers Wed and Thu. Other days make none (the email skips the section).

Standard hand-made card layout (tools/manual/card_template.py), receipt refs BW-<ddmmyy>-<HHMM>-H..H6,
logged in data/social/copies/log.json (kind "manual", status "made").
  python tools/group_posts.py            -> make today's set, no email (prints the texts; none on Tue/Thu/Sat/Sun)
  python tools/group_posts.py --daily    -> yesterday's single-day set on any day (by hand)
  python tools/group_posts.py --email    -> make and email
"""
import csv
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from card_styles import F, fit, card, bus, mix, NAVY, GREY, TICKET, RATINGS, surfer_face   # noqa: E402
from PIL import Image, ImageDraw   # noqa: E402
import weather   # noqa: E402
import caption_fit   # noqa: E402  every post at most 400 characters (12 Dec 2026)

try:
    from zoneinfo import ZoneInfo
    SYD = ZoneInfo("Australia/Sydney")
except Exception:  # pragma: no cover
    SYD = dt.timezone(dt.timedelta(hours=11))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
COPIES = os.path.join(DATA, "social", "copies")
SITE = "nbbuswatch.github.io"
DATA_START = dt.date(2026, 11, 27)
POST_DAYS = (0, 2, 4)   # Mon, Wed, Fri (25 Dec 2026)
NEXT = {0: "Wednesday's", 2: "Friday's", 4: "Monday's"}


def follow(now):
    return f"👍 Follow Northern Beaches Bus Watch so you don't miss {NEXT.get(now.weekday(), 'the next')} numbers 🚌"


# two-day sets (Wed and Fri): openings rotate so the groups don't all read the same
SPAN_HOOKS = ["🚌 How did {g}'s buses go on {span}?", "🚍 {g} bus check for {span}", "📊 {g} buses, {span}: the numbers",
              "🔎 {g} buses over {span}", "🚌 {g}'s buses on {span}, by the numbers", "🚍 Here's how {g}'s buses went on {span}"]

# Keolis Region 8 routes that serve each group's area (CDC routes aren't in these figures)
GROUPS = [
    {"key": "manly", "group": "Manly", "area": "Manly",
     "routes": ["144", "150X", "161", "162", "166", "167", "168X", "170X", "171X", "199"],
     "open": "🚌 How did Manly's buses go yesterday ({day})?"},
    {"key": "mosman", "group": "Mosman", "area": "Mosman",
     "routes": ["100", "111", "114", "228", "229", "230", "238", "243", "246", "249", "B1"],
     "open": "🚍 Mosman bus check for {day}"},
    {"key": "deewhy", "group": "Dee Why", "area": "Dee Why",
     "routes": ["154X", "160X", "166", "173X", "176X", "177", "177X", "178", "179", "199", "B1"],
     "open": "🚌 Dee Why buses: here's how {day} went"},
    {"key": "beaches", "group": "Northern Beaches", "area": "Northern Beaches", "routes": None,
     "open": "🚍 Northern Beaches buses, {day}: the numbers"},
    {"key": "pittwater", "group": "Narrabeen, Mona Vale & Pittwater", "area": "Narrabeen–Palm Beach", "tname": "Pittwater",
     "routes": ["B1", "BN1", "155", "156", "181X", "182", "185", "190X", "191", "192", "199"],
     "open": "🌊 Narrabeen, Mona Vale & Pittwater buses yesterday ({day})"},
    # added 15 Dec 2026 (owner's request): Region 8 routes with 10+ stops in North Sydney, Crows Nest,
    # Neutral Bay, Cremorne, Cammeray, Kirribilli and Milsons Point. Not used for the page's auto-post hooks.
    {"key": "northsydney", "group": "North Sydney", "area": "North Sydney", "hooks": False,
     "routes": ["100", "114", "144", "150X", "154X", "201", "225", "229", "230", "243", "246", "249", "263"],
     "open": "🏙 North Sydney's buses yesterday ({day}), by the numbers"},
]


def n(v):
    try:
        return int(float(v or 0))
    except ValueError:
        return 0


def one_in(c, s):
    return f"1 in {round(s / c)}" if c else "none"


def rows(path):
    with open(os.path.join(DATA, path), newline="") as fh:
        return list(csv.DictReader(fh))


def agg(rs):
    t = {"s": 0, "c": 0, "o": 0, "l": 0, "on": 0}
    for r in rs:
        t["s"] += n(r["scheduled"]); t["c"] += n(r["cancelled"]); t["o"] += n(r["observed"])
        t["l"] += n(r["late"]); t["on"] += n(r["ontime"])
    return t


def area_figures(g, routes_rows, days):
    keep = (lambda r: True) if g["routes"] is None else (lambda r: r["route"] in g["routes"])
    days = days if isinstance(days, (list, tuple)) else [days]
    want = {x.isoformat() for x in days}
    day = days[-1]
    d = [r for r in routes_rows if r["date"] in want and keep(r)]
    wk = {(day - dt.timedelta(days=i)).isoformat() for i in range(7)}
    w = [r for r in routes_rows if r["date"] in wk and r["date"] >= DATA_START.isoformat() and keep(r)]
    by = {}
    for r in d:
        by.setdefault(r["route"], []).append(r)
    per = {rt: agg(v) for rt, v in by.items()}
    worst_c = max(((rt, t) for rt, t in per.items() if t["c"]), key=lambda x: (x[1]["c"], x[1]["c"] / max(1, x[1]["s"])), default=None)
    late_c = [(rt, t) for rt, t in per.items() if t["o"] >= 15 * len(days)]
    worst_l = min(late_c, key=lambda x: (x[1]["on"] / x[1]["o"], -x[1]["o"]), default=None)
    return {"day": agg(d), "week": agg(w), "worst_c": worst_c, "worst_l": worst_l,
            "routes": sorted(per, key=lambda x: (len(x), x)) if g["routes"] is None else g["routes"]}


def band(v, steps, up):
    for i, e in enumerate(steps):
        if (v <= e) if up else (v >= e):
            return i
    return 4


def _pos(v, steps, up):
    v = round(v, 1)
    e = [0 if up else 100, *steps, 20 if up else 50]
    for i in range(5):
        lo, hi = e[i], e[i + 1]
        if (v <= hi) if up else (v >= hi):
            return i + min((v - lo) / (hi - lo), 0.999)
    return 4.97


def score(A):
    """Service rating for the area's day, same bands as the site dial and daily posts: the worse of
    % cancelled (1/3/6/10) and % on time (95/90/85/75). Returns (0..4.97, name, colour)."""
    d = A["day"]
    c = [_pos(100 * d["c"] / d["s"], [1, 3, 6, 10], True)] if d["s"] else [0]
    if d["o"] >= 50:
        c.append(_pos(100 * d["on"] / d["o"], [95, 90, 85, 75], False))
    s_ = max(c)
    name, col = RATINGS[min(int(s_), 4)]
    return s_, name, col


def question(g, A, i, when="yesterday"):
    d = A["day"]
    cx = 100 * d["c"] / d["s"] if d["s"] else 0
    ot = 100 * d["on"] / d["o"] if d["o"] else 100
    cb, lb = band(round(cx, 1), [1, 3, 6, 10], True), band(round(ot, 1), [95, 90, 85, 75], False)
    wc = A["worst_c"]
    big_cxl = wc and wc[1]["c"] >= 3 and wc[1]["c"] / max(1, wc[1]["s"]) >= 0.05   # one route clearly hit hard
    if lb >= 1 and lb >= cb and A["worst_l"] and not big_cxl:
        r = A["worst_l"][0]
        opts = [f"💬 Was your {r} running late {when}? How late? Tell us below 👇",
                f"💬 {r} riders, how late was your bus {when}? 👇",
                f"💬 Did a late {r} make you late {when}? Drop it in the comments 👇"]
    elif (cb >= 1 or big_cxl) and A["worst_c"]:
        r = A["worst_c"][0]
        opts = [f"💬 Did a cancelled {r} leave you stranded {when}? What time? 👇",
                f"💬 Was your {r} cancelled {when}? Tell us when 👇",
                f"💬 {r} riders, did a cancellation catch you out {when}? 👇"]
    else:
        opts = [f"💬 How's your bus been this week, {g['area']}? Tell us below 👇",
                "💬 Which route do you catch, and is it usually on time? 👇",
                "💬 Any bus dramas lately, or smooth sailing? Let us know 👇"]
    return opts[i % len(opts)]


def draw(g, A, day, ref, path, wx=None, days=None):
    days = days or [day]
    t = TICKET[0]
    W, H = 1080, 1350
    im = Image.new("RGBA", (W, H), t["bg"])
    dr = ImageDraw.Draw(im)
    for y in range(0, W + H, 60):
        dr.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
    x0, y0, x1, y1 = 60, 50, 1020, 1205
    card(im, (x0, y0, x1, y1), 36, t["paper"], 22, 10, 60)
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((x0, y0, x1, y0 + 110), 36, fill=t["acc"])
    dr.rectangle((x0, y0 + 60, x1, y0 + 110), fill=t["acc"])
    bus(dr, x0 + 45, y0 + 33, 30, "white", t["acc"], "white", None)
    dr.text((x0 + 130, y0 + 55), "NORTHERN BEACHES BUSES", font=F(38, "Black"), fill="white", anchor="lm")
    title = f"{g['area']} buses yesterday" if len(days) == 1 else f"{g['area']} buses, {days[0]:%a} & {days[-1]:%a}"
    dr.text((540, y0 + 185), title, font=fit(dr, title, "Black", 60, 880), fill=NAVY, anchor="mm")
    sub = "All Keolis routes on the Beaches" if g["routes"] is None else "Routes " + ", ".join(A["routes"])
    dr.text((540, y0 + 250), sub, font=fit(dr, sub, "SemiBold", 32, 880), fill=GREY, anchor="mm")
    dr.line((x0 + 50, y0 + 295, x1 - 50, y0 + 295), fill=mix(t["paper"], NAVY, .15), width=3)
    st = {"y": y0 + 345}

    def row(lab, val, col=NAVY, s=44, subline=None):
        y = st["y"]
        dr.text((x0 + 50, y), lab, font=F(30, "Bold"), fill=t["muted"], anchor="lm")
        dr.text((x1 - 50, y), val, font=fit(dr, val, "Black", s, 600), fill=col, anchor="rm")
        st["y"] += 76
        if subline:
            dr.text((x1 - 50, st["y"] - 40), subline, font=F(28, "SemiBold"), fill=GREY, anchor="rm")
            st["y"] += 14

    def line():
        dr.line((x0 + 50, st["y"] - 25, x1 - 50, st["y"] - 25), fill=mix(t["paper"], NAVY, .15), width=3)
        st["y"] += 10

    d, w = A["day"], A["week"]
    cols = [c for _, c in RATINGS]
    if len(days) == 1:
        row("DAY & TIME", f"{day.strftime('%a %-d %b %Y')} · whole day", NAVY, 40)
    else:
        row("DAYS", f"{days[0]:%a %-d} & {days[-1]:%a %-d %b %Y} · whole days", NAVY, 40)
    line()
    sc, nm, col = score(A)   # big service rating with the Bus Watch surfer face, like the daily Reel
    yb = st["y"] + 40
    dr.text((x0 + 50, yb), "SERVICE", font=F(30, "Bold"), fill=t["muted"], anchor="lm")
    word = nm.upper()
    fw = fit(dr, word, "Black", 76, 470)
    dr.text((x1 - 50, yb), word, font=fw, fill=col, anchor="rm")
    face = surfer_face(min(int(sc), 4), 150, (wx or {}).get("kind"))   # same stage as the rating word (5 = record face, not used here)
    im.alpha_composite(face, (int(x1 - 50 - dr.textlength(word, font=fw) - 165), int(yb - 82)))
    dr = ImageDraw.Draw(im)
    st["y"] += 170
    line()
    cx = 100 * d["c"] / d["s"] if d["s"] else 0
    row("CANCELLED", f"{d['c']:,} of {d['s']:,}" if d["c"] else f"None of {d['s']:,}",
        cols[band(round(cx, 1), [1, 3, 6, 10], True)], 44, f"about {one_in(d['c'], d['s'])} trips" if d["c"] else "every trip ran 🙌")
    if A["worst_c"]:
        rt, x = A["worst_c"]
        row("MOST CANCELLED", f"Route {rt} · {x['c']} of {x['s']}", "#d62d20" if x["c"] >= 3 else NAVY, 44,
            f"about {one_in(x['c'], x['s'])} trips")
    if d["o"]:
        ot = 100 * d["on"] / d["o"]
        row("ON TIME", f"{ot:.0f}%", cols[band(round(ot, 1), [95, 90, 85, 75], False)])
    if A["worst_l"]:
        rt, x = A["worst_l"]
        ot = 100 * x["on"] / x["o"]
        if ot < 95:
            row("MOST OFTEN LATE", f"Route {rt} · {ot:.0f}% on time", NAVY, 40)
    if wx:   # the day's weather (worst of the two days on Wed/Fri), context only (11 Dec 2026)
        row("WEATHER", f"{wx['label']}", NAVY, 40)
    line()
    row("LAST 7 DAYS", f"{w['c']:,} cancelled · {one_in(w['c'], w['s'])}", GREY, 40)
    row("REF", ref, t["muted"], 34)
    foot = "Northern Beaches bus network (Keolis Region 8) · School & charter excluded · Data: TfNSW"
    dr.text((540, 1245), foot, font=fit(dr, foot, "SemiBold", 26, 980), fill=t["foot"], anchor="mm")
    dr.text((540, 1295), SITE, font=F(34, "Black"), fill=NAVY, anchor="mm")
    im.convert("RGB").save(path)


def text_for(g, A, day, ref, i, wx=None, days=None, now=None):
    days = days or [day]
    d, w = A["day"], A["week"]
    dd = day.strftime("%a %-d %b")
    where = "on the Beaches" if g["routes"] is None else f"on {g['area']} routes"
    _, nm, _c = score(A)
    if len(days) == 1:
        hook, when, wxwhen = g["open"].format(day=dd), "yesterday", "yesterday"
    else:
        span = f"{days[0]:%a %-d} and {days[-1]:%a %-d %b}"
        hook = SPAN_HOOKS[i % len(SPAN_HOOKS)].format(g=g["group"], span=span)
        when, wxwhen = f"on {days[0]:%A} or {days[-1]:%A}", ""   # the label already names the day
    lines = [hook, "", f"{'✅' if nm == 'Good' else '🟡' if nm == 'Fair' else '🟠' if nm == 'Poor' else '🔴'} Service: {nm}", ""]
    lead = "" if len(days) == 1 else f"{days[0]:%a} and {days[-1]:%a}: "   # whole days only, named (25 Dec 2026)
    if d["c"]:
        lines.append(f"{lead}{d['c']:,} of {d['s']:,} trips {where} {'cancelled' if lead else 'were cancelled'}, about {one_in(d['c'], d['s'])}.")
    else:
        lines.append(f"{lead}Not one trip cancelled {where} 🙌 ({d['s']:,} trips due).")
    if A["worst_c"] and A["worst_c"][1]["c"] >= 2:
        rt, x = A["worst_c"]
        lines.append(f"🚩 Most cancelled: the {rt}, {x['c']} of {x['s']} trips (about {one_in(x['c'], x['s'])}).")
    if d["o"]:
        lines.append(f"🕒 On time: {100 * d['on'] / d['o']:.0f}%.")
    if A["worst_l"] and 100 * A["worst_l"][1]["on"] / A["worst_l"][1]["o"] < 90:
        rt, x = A["worst_l"]
        lines.append(f"🐢 Most often late: the {rt}, {100 * x['on'] / x['o']:.0f}% on time.")
    lines.append(f"📅 Last 7 days: {w['c']:,} cancelled {where} (about {one_in(w['c'], w['s'])} trips).")
    if wx and wx["kind"] != "fine":
        lines.append(f"{wx['emoji']} Weather{' ' + wxwhen if wxwhen else ''}: {wx['label']}")
    if g["routes"] is not None:
        lines += ["", "Routes counted: " + ", ".join(A["routes"])]
    lines += ["", question(g, A, i, when), "",
              "Worked out from Keolis's own live data, published by TfNSW as open data. School & charter excluded.",
              follow(now or dt.datetime.now(SYD)), "", f"🧾 Ref {ref}"]
    nxt = NEXT.get((now or dt.datetime.now(SYD)).weekday(), "the next")
    return caption_fit.fit("\n".join(lines), short_follow=f"👍 Follow for {nxt} numbers 🚌")


def span_weather(days):
    """The worst weather over the days (storm > rain > hot > fine), with the day it fell on."""
    order = {"storm": 3, "rain": 2, "hot": 1, "fine": 0}
    best = None
    for x in days:
        w = weather.day(x)
        if w and (best is None or order.get(w["kind"], 0) > order.get(best["kind"], 0)):
            best = dict(w, when=x)
    if best and len(days) > 1 and best["kind"] != "fine":
        best["label"] = f"{best['when']:%a} {best['label']}"
    return best


def make_all(now=None):
    now = now or dt.datetime.now(SYD)
    by_hand = "--daily" in sys.argv
    if now.weekday() == 0 and not by_hand:   # Mondays: last week's roundup instead (15 Dec 2026)
        return make_week(now)
    if now.weekday() not in POST_DAYS and not by_hand:   # Mon, Wed, Fri only (25 Dec 2026)
        return []
    day = now.date() - dt.timedelta(days=1)
    # Wed covers Mon and Tue, Fri covers Wed and Thu (the days since the last group post)
    days = [day] if by_hand else [day - dt.timedelta(days=1), day]
    routes_rows = rows("history/r8_routes_daily.csv")
    try:
        upd = json.load(open(os.path.join(DATA, "summary.json")))["updated"]
        hhmm = dt.datetime.fromisoformat(upd).astimezone(SYD).strftime("%H%M")
    except Exception:
        hhmm = now.strftime("%H%M")
    base = f"BW-{now:%d%m%y}-{hhmm}-H"
    os.makedirs(COPIES, exist_ok=True)
    out = []
    wx = span_weather(days)
    for k, g in enumerate(GROUPS):
        ref = base if k == 0 else f"{base}{k + 1}"
        A = area_figures(g, routes_rows, days)
        if not A["day"]["s"]:
            continue
        img = os.path.join(COPIES, f"{ref}.png")
        draw(g, A, day, ref, img, wx, days)
        txt = text_for(g, A, day, ref, day.toordinal() + k, wx, days, now)
        out.append({"group": g["group"], "ref": ref, "image": img, "text": txt,
                    "comment": f"Live times and every route 👉 {SITE}",
                    "span": f"{days[0]:%a} and {days[-1]:%a}" if len(days) > 1 else "",
                    "figures": {"day": day.isoformat(), "days": [x.isoformat() for x in days], **{f"day_{a}": b for a, b in A["day"].items()},
                                **{f"week_{a}": b for a, b in A["week"].items()},
                                "worst_cancelled": A["worst_c"][0] if A["worst_c"] else "",
                                "worst_late": A["worst_l"][0] if A["worst_l"] else ""}})
    log_them(out, now)
    return out


# ---------------------------------------------------------------------------------------------------------
# WEEKLY ROUNDUP (15 Dec 2026, owner's request): on Mondays the 9am set is last week's roundup (Mon to Sun)
# instead of yesterday's figures. Same groups, same card layout, same refs and email.
WEEK_FOLLOW = "👍 Follow Northern Beaches Bus Watch so you don't miss Wednesday's numbers 🚌"
SRC = "Worked out from Keolis's own live data, published by TfNSW."
WEEK_HOOKS = ["📊 {area} buses, {span}", "🗓 {area}'s bus week in review, {span}", "🚌 How did {area}'s buses do last week?",
              "🚍 {area} buses, last week", "📋 Last week on {area}'s buses ({span})", "🔎 {area} buses: the week that was, {span}"]


def week_figures(g, routes_rows, start):
    keep = (lambda r: True) if g["routes"] is None else (lambda r: r["route"] in g["routes"])
    wk = {(start + dt.timedelta(days=i)).isoformat() for i in range(7)}
    pw = {(start - dt.timedelta(days=7 - i)).isoformat() for i in range(7)}
    w = [r for r in routes_rows if r["date"] in wk and keep(r)]
    p = [r for r in routes_rows if r["date"] in pw and r["date"] >= DATA_START.isoformat() and keep(r)]
    per, byd = {}, {}
    for r in w:
        per.setdefault(r["route"], []).append(r)
        byd.setdefault(r["date"], []).append(r)
    per = {k: agg(v) for k, v in per.items()}
    byd = {k: agg(v) for k, v in byd.items()}
    wc = max(((k, t) for k, t in per.items() if t["c"]), key=lambda x: (x[1]["c"], x[1]["c"] / max(1, x[1]["s"])), default=None)
    lc = [(k, t) for k, t in per.items() if t["o"] >= 100]
    wl = min(lc, key=lambda x: (x[1]["on"] / x[1]["o"], -x[1]["o"]), default=None)
    wd = max(((k, t) for k, t in byd.items() if t["c"]), key=lambda x: (x[1]["c"], x[1]["c"] / max(1, x[1]["s"])), default=None)
    prev = agg(p)
    return {"day": agg(w), "week": agg(w), "prev": prev if len({r["date"] for r in p}) == 7 else None,
            "worst_c": wc, "worst_l": wl, "worst_d": wd, "days": len(byd),
            "routes": sorted(per, key=lambda x: (len(x), x)) if g["routes"] is None else g["routes"]}


def draw_week(g, A, start, ref, path, made):
    t = TICKET[0]
    W, H = 1080, 1350
    im = Image.new("RGBA", (W, H), t["bg"])
    dr = ImageDraw.Draw(im)
    for y in range(0, W + H, 60):
        dr.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
    x0, y0, x1, y1 = 60, 50, 1020, 1205
    card(im, (x0, y0, x1, y1), 36, t["paper"], 22, 10, 60)
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((x0, y0, x1, y0 + 110), 36, fill=t["acc"])
    dr.rectangle((x0, y0 + 60, x1, y0 + 110), fill=t["acc"])
    bus(dr, x0 + 45, y0 + 33, 30, "white", t["acc"], "white", None)
    dr.text((x0 + 130, y0 + 55), "NORTHERN BEACHES BUSES", font=F(38, "Black"), fill="white", anchor="lm")
    title = f"{g['area']} buses last week"
    dr.text((540, y0 + 185), title, font=fit(dr, title, "Black", 60, 880), fill=NAVY, anchor="mm")
    sub = "All Keolis routes on the Beaches" if g["routes"] is None else "Routes " + ", ".join(A["routes"])
    dr.text((540, y0 + 250), sub, font=fit(dr, sub, "SemiBold", 32, 880), fill=GREY, anchor="mm")
    dr.line((x0 + 50, y0 + 295, x1 - 50, y0 + 295), fill=mix(t["paper"], NAVY, .15), width=3)
    st = {"y": y0 + 345}

    def row(lab, val, col=NAVY, s=44, subline=None):
        y = st["y"]
        dr.text((x0 + 50, y), lab, font=F(30, "Bold"), fill=t["muted"], anchor="lm")
        dr.text((x1 - 50, y), val, font=fit(dr, val, "Black", s, 600), fill=col, anchor="rm")
        st["y"] += 76
        if subline:
            dr.text((x1 - 50, st["y"] - 40), subline, font=fit(dr, subline, "SemiBold", 28, 640), fill=GREY, anchor="rm")
            st["y"] += 14

    def line():
        dr.line((x0 + 50, st["y"] - 25, x1 - 50, st["y"] - 25), fill=mix(t["paper"], NAVY, .15), width=3)
        st["y"] += 10

    w, p = A["week"], A["prev"]
    cols = [c for _, c in RATINGS]
    end = start + dt.timedelta(days=6)
    row("DAY & TIME", f"{made.strftime('%a %-d %b %Y')} · {made.strftime('%-I:%M%p').lower()}", NAVY, 40)
    row("PERIOD", f"{start.strftime('%a %-d')} – {end.strftime('%a %-d %b %Y')}" if start.month == end.month
        else f"{start.strftime('%a %-d %b')} – {end.strftime('%a %-d %b %Y')}", NAVY, 40)
    line()
    sc, nm, col = score(A)
    yb = st["y"] + 30
    dr.text((x0 + 50, yb), "SERVICE", font=F(30, "Bold"), fill=t["muted"], anchor="lm")
    word = nm.upper()
    fw = fit(dr, word, "Black", 76, 470)
    dr.text((x1 - 50, yb), word, font=fw, fill=col, anchor="rm")
    face = surfer_face(min(int(sc), 4), 130)
    im.alpha_composite(face, (int(x1 - 50 - dr.textlength(word, font=fw) - 145), int(yb - 70)))
    dr = ImageDraw.Draw(im)
    st["y"] += 140
    line()
    cx = 100 * w["c"] / w["s"]
    row("CANCELLED", f"{w['c']:,} of {w['s']:,}" if w["c"] else f"None of {w['s']:,}",
        cols[band(round(cx, 1), [1, 3, 6, 10], True)], 44, f"about {one_in(w['c'], w['s'])} trips" if w["c"] else "every trip ran 🙌")
    if A["worst_c"]:
        rt, x = A["worst_c"]
        row("MOST CANCELLED", f"Route {rt} · {x['c']} of {x['s']:,}", "#d62d20" if x["c"] / x["s"] >= 0.04 else NAVY, 44,
            f"about {one_in(x['c'], x['s'])} trips")
    if w["o"]:
        ot = 100 * w["on"] / w["o"]
        sl = None
        if A["worst_l"] and 100 * A["worst_l"][1]["on"] / A["worst_l"][1]["o"] < 95:
            rt, x = A["worst_l"]
            sl = f"most often late: route {rt}, {100 * x['on'] / x['o']:.0f}% on time"
        row("ON TIME", f"{ot:.0f}%", cols[band(round(ot, 1), [95, 90, 85, 75], False)], 44, sl)
    if A["worst_d"]:
        d, x = A["worst_d"]
        row("WORST DAY", f"{dt.date.fromisoformat(d).strftime('%a %-d %b')} · {x['c']} cancelled", NAVY, 40)
    line()
    if p and p["s"]:
        row("WEEK BEFORE", f"{p['c']:,} cancelled · {one_in(p['c'], p['s'])}" if p["c"] else "none cancelled", GREY, 40)
    row("REF", ref, t["muted"], 34)
    foot = "Northern Beaches bus network (Keolis Region 8) · School & charter excluded · Data: TfNSW"
    dr.text((540, 1245), foot, font=fit(dr, foot, "SemiBold", 26, 980), fill=t["foot"], anchor="mm")
    dr.text((540, 1295), SITE, font=F(34, "Black"), fill=NAVY, anchor="mm")
    im.convert("RGB").save(path)


def week_question(A, i):
    w = A["week"]
    cx = 100 * w["c"] / w["s"] if w["s"] else 0
    ot = 100 * w["on"] / w["o"] if w["o"] else 100
    wc, wl = A["worst_c"], A["worst_l"]
    if wc and wc[1]["c"] >= 3 and (cx >= 1 or wc[1]["c"] / wc[1]["s"] >= 0.03 or ot >= 90):
        r, c = wc[0], wc[1]["c"]
        opts = [f"💬 Did a cancelled {r} leave you waiting last week? Which day? 👇",
                f"💬 Catch the {r}? Did a cancellation hit you last week? 👇",
                f"💬 {r} riders, what time was the one that didn't show? 👇",
                f"💬 Was your {r} one of the {c}? Tell us when 👇"]
    elif wl and 100 * wl[1]["on"] / wl[1]["o"] < 90:
        r = wl[0]
        opts = [f"💬 Was your {r} running late last week? How late? 👇",
                f"💬 {r} riders, how often were you late last week? 👇",
                f"💬 Did a late {r} make you late last week? 👇"]
    else:
        opts = ["💬 How did your bus go last week? Tell us below 👇",
                "💬 Which route do you catch, and did it turn up last week? 👇",
                "💬 Any bus dramas last week, or smooth sailing? 👇"]
    return opts[i % len(opts)]


def text_week(g, A, start, ref, i):
    w, p = A["week"], A["prev"]
    end = start + dt.timedelta(days=6)
    span = f"{start.day} to {end.day} {end:%b}" if start.month == end.month else f"{start:%-d %b} to {end:%-d %b}"
    name = g.get("tname", g["area"])
    where = "on the Beaches" if g["routes"] is None else f"on {name} routes"
    hook = WEEK_HOOKS[i % len(WEEK_HOOKS)].format(area=name, span=span)
    if w["c"]:
        cx = f"{w['c']:,} of {w['s']:,} trips {where} cancelled, about {one_in(w['c'], w['s'])}"
        if p and p["s"]:
            if i % 2:
                cx += f" ({p['c']:,} the week before)."
            else:
                cx += "." + (f" Down from {p['c']:,}." if p["c"] > w["c"] else f" Up from {p['c']:,}." if p["c"] < w["c"] else " Same as the week before.")
        else:
            cx += "."
    else:
        cx = f"Not one trip cancelled {where} 🙌 ({w['s']:,} trips due)."
    must = [hook, "", cx]
    opt = []
    if A["worst_c"] and A["worst_c"][1]["c"] >= 2:
        r, x = A["worst_c"]
        must.append([f"🚩 The {r} lost the most: {x['c']}.", f"🚩 Route {r} had the most: {x['c']}, about {one_in(x['c'], x['s'])}.",
                     f"🚩 The {r} copped {x['c']}.", f"🚩 Most cancelled: the {r}, {x['c']} of {x['s']:,}."][i % 4])
    if w["o"]:
        opt.append(("ot", f"🕒 {100 * w['on'] / w['o']:.0f}% on time."))
    if A["worst_d"] and A["worst_d"][1]["c"] >= 2:
        d, x = A["worst_d"]
        opt.append(("wd", f"📅 Worst day: {dt.date.fromisoformat(d):%a %-d %b}, {x['c']}."))
    tail = ["", week_question(A, i), ""]
    end_ = [WEEK_FOLLOW, "", f"🧾 Ref {ref}"]
    txt = ""
    for src in ([SRC], []):   # keep the source line if we can, dropping worst day, then on time, first
        for k in range(len(opt), -1, -1):
            txt = "\n".join(must + [o for _, o in opt[:k]] + tail + src + end_)
            if caption_fit.clen(txt) <= caption_fit.CAP:
                return txt
    return caption_fit.fit(txt)


def make_week(now):
    start = now.date() - dt.timedelta(days=7)          # last Monday
    routes_rows = rows("history/r8_routes_daily.csv")
    try:
        upd = json.load(open(os.path.join(DATA, "summary.json")))["updated"]
        hhmm = dt.datetime.fromisoformat(upd).astimezone(SYD).strftime("%H%M")
    except Exception:
        hhmm = now.strftime("%H%M")
    base = f"BW-{now:%d%m%y}-{hhmm}-H"
    os.makedirs(COPIES, exist_ok=True)
    out = []
    wkno = start.toordinal() // 7
    for k, g in enumerate(GROUPS):
        ref = base if k == 0 else f"{base}{k + 1}"
        A = week_figures(g, routes_rows, start)
        if not A["week"]["s"]:
            continue
        img = os.path.join(COPIES, f"{ref}.png")
        draw_week(g, A, start, ref, img, now)
        txt = text_week(g, A, start, ref, wkno + k)
        out.append({"group": g["group"], "ref": ref, "image": img, "text": txt, "weekly": True,
                    "comment": f"Live times and every route 👉 {SITE}",
                    "figures": {"week_start": start.isoformat(), "days_tracked": A["days"],
                                **{f"week_{a}": b for a, b in A["week"].items()},
                                **({f"prev_{a}": b for a, b in A["prev"].items()} if A["prev"] else {}),
                                "worst_cancelled": A["worst_c"][0] if A["worst_c"] else "",
                                "worst_late": A["worst_l"][0] if A["worst_l"] else "",
                                "worst_day": A["worst_d"][0] if A["worst_d"] else ""}})
    log_them(out, now)
    return out


def log_them(posts, now):
    p = os.path.join(COPIES, "log.json")
    try:
        log = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        log = []
    have = {e.get("ref") for e in log}
    for x in posts:
        if x["ref"] in have:
            continue
        log.insert(0, {"id": x["ref"], "ref": x["ref"], "kind": "manual", "status": "weekly roundup made for groups, paste by hand" if x.get("weekly") else "made for groups, paste by hand",
                       "group": x["group"], "posted_at": now.isoformat(timespec="minutes"),
                       "facebook_text": x["text"], "facebook_has_image": True,
                       "image": os.path.basename(x["image"]), "figures": x["figures"]})
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(log, fh, indent=1, ensure_ascii=False)


def render(posts):
    """(plain text, html, inline images [(cid, path)], attachments [(filename, path)]) for the posts.
    Used by the one daily email (tools/daily_email.py) and by email() below."""
    import html
    plain, parts, inline, attach = [], [], [], []
    for i, x in enumerate(posts):
        cid = f"grp{i}"
        inline.append((cid, x["image"]))
        attach.append((f"{x['group']} {x['ref']}.png", x["image"]))   # also as plain attachments, easy to save to the phone
        plain += [f"== {x['group']} ==", x["text"], "", "First comment:", x["comment"], "", ""]
        parts.append(f"<h3 style='font-family:sans-serif'>{html.escape(x['group'])}</h3>"
                     f"<img src='cid:{cid}' width='360' style='border-radius:8px'><br>"
                     f"<p style='font-family:sans-serif;color:#555'>Post text (hold to copy):</p>"
                     f"<pre style='white-space:pre-wrap;font-size:15px;background:#f4f6f8;padding:10px'>{html.escape(x['text'])}</pre>"
                     f"<p style='font-family:sans-serif;color:#555'>First comment:</p>"
                     f"<pre style='white-space:pre-wrap;font-size:15px;background:#f4f6f8;padding:10px'>{html.escape(x['comment'])}</pre><hr>")
    return "\n".join(plain), "".join(parts), inline, attach


def email(posts, now):
    """Send the posts on their own. Normally they go in the one daily email instead (17 Dec 2026)."""
    import smtplib
    from email.message import EmailMessage
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        print("No GMAIL_USER / GMAIL_APP_PASSWORD: not emailed")
        return False
    m = EmailMessage()
    m["Subject"] = "Weekly roundup group posts" if posts and posts[0].get("weekly") else "Group posts"
    m["From"] = f"Bus Watch <{user}>"
    m["To"] = os.environ.get("REPORT_TO") or "nbbuswatch@gmail.com"   # Bus Watch inbox, not the sending account
    plain, body, inline, attach = render(posts)
    m.set_content(plain)
    m.add_alternative("<div>" + body + "</div>", subtype="html")
    htmlpart = m.get_payload()[1]
    for cid, path in inline:
        with open(path, "rb") as fh:
            htmlpart.add_related(fh.read(), maintype="image", subtype="png", cid=f"<{cid}>", filename=os.path.basename(path))
    for name, path in attach:
        with open(path, "rb") as fh:
            m.add_attachment(fh.read(), maintype="image", subtype="png", filename=name)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as s:
        s.login(user, pw)
        s.send_message(m)
    print("Group posts emailed:", ", ".join(x["ref"] for x in posts))
    return True


def main():
    now = dt.datetime.now(SYD)
    posts = make_all(now)
    for x in posts:
        print(f"== {x['group']} ({x['image']}) ==\n{x['text']}\n")
    if "--email" in sys.argv:
        email(posts, now)


if __name__ == "__main__":
    main()
