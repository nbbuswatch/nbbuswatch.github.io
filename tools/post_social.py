"""Post the tracker's figures to the Facebook Page.

  python tools/post_social.py auto       -> run by the collector every 5 min; posts the afternoon summary once a day
  python tools/post_social.py summary    -> post the summary now
  python tools/post_social.py weekly     -> post last week's review now (Mondays 8am automatically)
  python tools/post_social.py story      -> post the morning story now (cancellations ahead this morning by route + last hour + yesterday line; 6:45am automatically)
  add --dry-run to only build the image and text (saved in data/social/)

One post a day at POST_AT (Sydney time): today so far, the last 7 days and the last 30 days, with a link to the site.
Needs the GitHub secrets FB_PAGE_ID and FB_PAGE_TOKEN; without them nothing is posted.
"""
import tempfile
import csv
import datetime as dt
import json
import os
import random
import re
import sys
from collections import Counter
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import card_styles  # noqa: E402  pool of 20 post image designs
import caption_fit  # noqa: E402  every caption at most 400 characters (12 Dec 2026)
import weather  # noqa: E402  live weather for the post images (11 Dec 2026)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
OUT_DIR = os.path.join(DATA, "social")
STATE = os.path.join(OUT_DIR, "posted.json")
SITE = "https://nbbuswatch.github.io/"
INSTALL = SITE + "install/"
SYD = ZoneInfo("Australia/Sydney")
FB_API = "https://graph.facebook.com/v26.0"
PAGE_ID = "1455302057670675"   # Northern Beaches Bus Watch (public)
POST_AT = (17, 30)       # 5:30 pm, mid evening peak while commuters are on the bus home
SUNDAY_POST_AT = (18, 0)  # Sundays 6:00 pm (Sunday FB evening peak 6-7 pm)
WEEKLY_AT = (9, 0)       # Mondays 9:00 am (Monday FB peak 9-10 am): week in review (Monday to Sunday just gone)
STORY_AT, STORY_UNTIL = (6, 45), 10   # morning story: cancellations ahead this morning by route, last hour, yesterday; 6:45-10 am (25 Dec 2026)
POST_UNTIL, WEEKLY_UNTIL = 21, 12   # if the tracker was down, skip the post rather than send it late at night
# 27 Dec 2026 (owner's call after the Business Suite numbers): the daily Reel goes out 3 days a week, not every
# day: Tue + Sun = the day's numbers, Thu = a "useful" Reel (how to use the site). Other days post only on a
# bad day (Bad / Extremely bad, or a new record). Mon weekly and the Saturday rotation are unchanged.
REEL_DAYS = {1: "numbers", 3: "useful", 6: "numbers"}
MORNING_AT, MORNING_UNTIL = (8, 0), 12   # morning slot: yesterday's whole day
# Two-week test, morning (8am) vs evening (5:30pm, Sun 6pm). Each weekday gets one of each.
# Compare with tools/time_test.py on a fresh Business Suite export after 10 Jan 2027.
TIME_TEST = {"2026-12-29": "am", "2026-12-31": "pm", "2027-01-03": "am",
             "2027-01-05": "pm", "2027-01-07": "am", "2027-01-10": "pm"}
MAX_TRIES = 3
DATA_START = dt.date(2026, 11, 27)   # first full day of tracking (26 Nov was only part-tracked); weekly review ignores earlier days
LAST_PHOTO = None   # id of the photo just uploaded to Facebook; Instagram re-uses its image
IG_RESULT = ""      # what happened on Instagram in this run, saved in posted.json
LAST_ERROR = ""   # why the last Facebook post failed (token removed), saved in posted.json


def rows(path):
    with open(os.path.join(DATA, path), newline="") as f:
        return list(csv.DictReader(f))


def n(v):
    try:
        return int(float(v or 0))
    except ValueError:
        return 0


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "–"


def one_in(a, b):
    """Cancellation rate in plain words: '1 in 22'. Used instead of % for cancellations."""
    if not b:
        return "–"
    if not a:
        return "none"
    return f"1 in {max(1, round(b / a)):,}"


def period(daily, route_rows, dates):
    dates = {d for d in dates if d >= DATA_START.isoformat()}   # 26 Nov was only part-tracked: never counted
    days = [r for r in daily if r["date"] in dates and n(r["scheduled"])]
    sched = sum(n(r["scheduled"]) for r in days)
    cxl = sum(n(r["cancelled"]) for r in days)
    obs = sum(n(r["observed"]) for r in days)
    on = sum(n(r.get("ontime")) for r in days)
    peak = {k: sum(n(r.get(k)) for r in days) for k in
            ("am_scheduled", "am_cancelled", "pm_scheduled", "pm_cancelled", "am_observed", "am_late", "pm_observed", "pm_late")}
    worst = Counter()
    for r in route_rows:
        if r["date"] in dates:
            worst[r["route"]] += n(r["cancelled"])   # (dates already trimmed to DATA_START above)
    return {"days": len(days), "sched": sched, "cxl": cxl, "obs": obs, "on": on, "peak": peak,
            "worst": worst_tied(worst),
            "first": min((r["date"] for r in days), default=None)}


def worst_tied(counter, cap=3):
    """(route label, count) for the worst route; tied routes are all named ("B1 & 144"), up to cap."""
    top = counter.most_common()
    if not top or not top[0][1]:
        return None
    tied = sorted(r for r, c in top if c == top[0][1])
    label = " & ".join(tied[:cap]) + (f" +{len(tied) - cap} more" if len(tied) > cap else "")
    return (label, top[0][1])


# Disappointed opening line when the day is bad. Aimed at the service, never at drivers or a party.
BAD_CXL, VERY_BAD_CXL, BAD_ONTIME = 3.0, 6.0, 85.0   # % cancelled, % cancelled, % on time
BAD_LINES = [
    "😞 Another disappointing day for Beaches bus users.",
    "😞 Not good enough today. Commuters deserve better.",
    "😔 Plenty of people left waiting at stops today.",
    "😞 A rough day on the Beaches buses.",
    "😕 Not the service the Beaches should be getting.",
    "😞 Disappointing numbers again today.",
    "😔 Another day of waiting for buses that didn't come.",
    "😞 Today fell short. Again.",
]
VERY_BAD_LINES = [
    "😞 A really bad day for Beaches commuters.",
    "😔 Hard to sugar-coat this one. A really poor day.",
    "😞 A very poor day. Commuters deserve far better.",
    "😠 Not acceptable. Far too many buses let people down today.",
    "😞 One of those days where the bus just didn't turn up.",
    "😔 Grim numbers today for anyone relying on the bus.",
]
LATE_LINES = [
    "😞 Disappointing day: too many buses running late.",
    "😔 Lots of late running today. Not good enough.",
    "😕 If your bus was late today, you weren't alone.",
    "😞 Timetable? More of a suggestion today.",
]


WEEK_BAD_LINES = [
    "😞 Another disappointing week for Beaches bus users.",
    "😞 Not good enough last week. Commuters deserve better.",
    "😔 A week of too many no-shows at Beaches bus stops.",
    "😕 Not the service the Beaches should be getting.",
    "😞 Last week fell short. Again.",
]
WEEK_VERY_BAD_LINES = [
    "😞 A really bad week for Beaches commuters.",
    "😔 Hard to sugar-coat this one. A really poor week.",
    "😠 Not acceptable. Far too many buses let people down last week.",
    "😞 A very poor week. Commuters deserve far better.",
]
WEEK_LATE_LINES = [
    "😞 Disappointing week: too many buses running late.",
    "😔 Lots of late running last week. Not good enough.",
    "😕 If your bus was late last week, you weren't alone.",
]


# Service rating, same bands as the live dial on the site. Takes the worse of the whole period and the
# AM / PM peaks, so a terrible evening peak isn't averaged away by a quiet middle of the day.
RATINGS = [("Good", "#2e9e3e"), ("Fair", "#f2c200"), ("Poor", "#f08a00"), ("Bad", "#d62d20"), ("Extremely bad", "#8e0e0e")]
CXL_STEPS = [1, 3, 6, 10]      # % cancelled: upper edge of Good, Fair, Poor, Bad
OTR_STEPS = [95, 90, 85, 75]   # % on time: lower edge of Good, Fair, Poor, Bad (TfNSW contract target is 95%)


def _pos(v, steps, up):
    v = round(v, 1)   # rate the same one-decimal figure the post shows
    e = [0 if up else 100, *steps, 20 if up else 50]
    for i in range(5):
        lo, hi = e[i], e[i + 1]
        if (v <= hi) if up else (v >= hi):   # a value on the edge belongs to the better band
            return i + min((v - lo) / (hi - lo), 0.999)
    return 4.97


def rating(p):
    """Return (position 0..5, 'cxl' or 'late') for a period dict from period()."""
    cands = []
    if p["sched"]:
        cands.append((_pos(100 * p["cxl"] / p["sched"], CXL_STEPS, True), "cxl"))
    if p["obs"] >= 100:
        cands.append((_pos(100 * p["on"] / p["obs"], OTR_STEPS, False), "late"))
    pk = p.get("peak") or {}
    for side in ("am", "pm"):
        if pk.get(f"{side}_scheduled", 0) >= 30:
            cands.append((_pos(100 * pk[f"{side}_cancelled"] / pk[f"{side}_scheduled"], CXL_STEPS, True), "cxl"))
        if pk.get(f"{side}_observed", 0) >= 50:   # peaks record late, not on time: early buses count as on time here
            cands.append((_pos(100 - 100 * pk[f"{side}_late"] / pk[f"{side}_observed"], OTR_STEPS, False), "late"))
    if not cands:
        return 0.0, "cxl"
    s, why = max(cands)
    return max(0.0, min(4.97, s)), why


def tone(d, today, pools=None):
    """Disappointed opening line when the rating is Poor or worse, else ''."""
    very_bad, bad, late = pools or (VERY_BAD_LINES, BAD_LINES, LATE_LINES)
    s, why = rating(d)
    lvl = int(s)
    # Different line each day; stepping by 5 (coprime with every pool size) means no repeat on back-to-back days.
    pick = lambda lines: lines[(today.toordinal() * 5) % len(lines)]
    if lvl < 2:
        return ""
    if why == "late":
        return pick(late)
    return pick(very_bad if lvl >= 3 else bad)


def draw_dial(im, cx, cy, r, score, label):
    """Corner dial (speedo style): five-colour arc band, slim needle, and the rating underneath."""
    import math
    d = ImageDraw.Draw(im)
    w = max(8, int(r * .26))
    ro = r + 8
    for i, (_, col) in enumerate(RATINGS):
        d.arc((cx - ro, cy - ro, cx + ro, cy + ro), 180 + 36 * i + (1.2 if i else 0), 216 + 36 * i - (1.2 if i < 4 else 0), fill=col, width=w)
    ang = math.radians(180 - score * 36)
    k = max(5, r // 12)
    tip = (cx + (ro - w * .3) * math.cos(ang), cy - (ro - w * .3) * math.sin(ang))
    d.line((cx, cy, *tip), fill="white", width=k)
    d.ellipse((tip[0] - k / 2, tip[1] - k / 2, tip[0] + k / 2, tip[1] + k / 2), fill="white")
    d.ellipse((cx - k * 1.6, cy - k * 1.6, cx + k * 1.6, cy + k * 1.6), fill="white")
    name, col = RATINGS[int(score)]
    txt_col = {"Fair": "#ffd84d", "Poor": "#ffa53d", "Bad": "#ff7b6e", "Extremely bad": "#ff4d4d"}.get(name, "#5fd36f")
    f1, f2 = font(22), font(30, True)
    d.text((cx - d.textlength(label, font=f1) / 2, cy + 16), label, font=f1, fill="#9fc3f0")
    d.text((cx - d.textlength(name.upper(), font=f2) / 2, cy + 42), name.upper(), font=f2, fill=txt_col)


def grabbed_at(now):
    """Time the figures were last collected (summary.json 'updated'), Sydney time, e.g. '5:32 pm'."""
    try:
        with open(os.path.join(DATA, "summary.json")) as fh:
            t = dt.datetime.fromisoformat(json.load(fh)["updated"]).astimezone(SYD)
        if t.date() == now.date():
            now = t
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return now.strftime("%-I:%M %p").lower()


# Suspected ghost buses stay off every auto post (5:30pm daily, Monday weekly, 7am story) until the ghost-bus
# work is done (week of 11 Dec 2026): the count can include faulty trackers. The site still shows them.
DAILY_GHOSTS = False


def ghost_info():
    """Today's ghost buses from live.json: trips due 5+ min ago, not cancelled, no bus seen on tracking.
    Returns (count, line for posts) or (0, "")."""
    try:
        L = load_json(os.path.join(DATA, "live.json"))
    except (OSError, ValueError):
        return 0, ""
    n = L.get("ghost_count") or 0
    if L.get("date") != dt.datetime.now(SYD).date().isoformat() or not n:
        return 0, ""
    since = L.get("ghost_since") or ""
    note = f" (counted from {fmt_time(since)})" if since and since > "05:30" else ""
    worst = (L.get("ghost_routes") or [[None, 0]])[0]
    tail = f" Most on the {worst[0]} ({worst[1]})." if worst[0] and worst[1] >= 3 else ""
    return n, (f"👻 Suspected ghost buses*: {n} trip{'' if n == 1 else 's'} weren't cancelled, but no bus ever showed up "
               f"on tracking{note}.{tail}\n"
               f"*No bus reported its position on these trips. Some may be real buses with a faulty tracker.")


def figures():
    now = dt.datetime.now(SYD)
    today = now.date()
    at = grabbed_at(now)
    daily = rows("history/r8_daily.csv")
    routes = rows("history/r8_routes_daily.csv")
    span = lambda k: {(today - dt.timedelta(days=i)).isoformat() for i in range(k)}
    d, w, m = period(daily, routes, span(1)), period(daily, routes, span(7)), period(daily, routes, span(30))
    if not d["sched"]:
        sys.exit("No figures for today yet; nothing to post.")
    def since(p, full):
        if p["days"] >= full:
            return ""
        return f" (since {dt.date.fromisoformat(p['first']).strftime('%-d %b')})"
    ontime = lambda p, need: f", {pct(p["on"], p["obs"])} on time" if p["obs"] >= need else ""
    when = today.strftime("%A %-d %B")
    mood = tone(d, today)
    show_month = m["days"] > w["days"]   # hide 30 days until there's more than a week of data
    # Under 30 days of data, say where the figure starts rather than calling it "last 30 days"
    month_label = f"Since {dt.date.fromisoformat(m['first']).strftime('%-d %b')}" if since(m, 30) else "Last 30 days"
    text = "\n".join(
        [f"🚍 Northern Beaches buses – {when}, as at {at} 🌊", ""]
        + ([mood, ""] if mood else [])
        + [f"🚌 Today: {d['cxl']} cancelled (about {one_in(d['cxl'], d['sched'])} trips){ontime(d, 100)}"]
        + ([ghost_info()[1]] if DAILY_GHOSTS and ghost_info()[0] else [])
        + [f"📅 Last 7 days: {w['cxl']:,} cancelled (about {one_in(w['cxl'], w['sched'])} trips){ontime(w, 300)}"]
        + ([f"🗓️ {month_label}: {m['cxl']:,} cancelled (about {one_in(m['cxl'], m['sched'])} trips){ontime(m, 300)}"] if show_month else [])
        + ([f"🚩 Most cancelled route, last 7 days: {w['worst'][0]} ({w['worst'][1]} cancelled)"] if w["worst"] else [])
        + ["",
           "ℹ️ Keolis Region 8 only. School & charter services excluded.",
           f"👉 Full figures: {SITE}",
           f"📲 Free app: {INSTALL}",
           FOLLOW])
    blocks = [("Today so far", d, ""), ("Last 7 days", w, since(w, 7).strip(" ()"))]
    if show_month:
        blocks.append(("Last 30 days", m, since(m, 30).strip(" ()")))
    alt = (f"Northern Beaches bus figures for {when} as at {at}: today {d['cxl']} cancelled, last 7 days {w['cxl']}, "
           f"{month_label[0].lower() + month_label[1:]} {m['cxl']}.")
    return {"when": when, "short": today.strftime("%a %-d %b"), "at": at, "blocks": blocks, "text": text, "alt": alt,
            "worst": w["worst"], "score": rating(d)[0]}


def weekly_figures():
    """Monday morning week in review: Monday to Sunday just gone, compared with the week before."""
    today = dt.datetime.now(SYD).date()
    end = today - dt.timedelta(days=today.weekday() + 1)          # last Sunday
    week_all = [(end - dt.timedelta(days=i)).isoformat() for i in range(7)]
    week = [d for d in week_all if d >= DATA_START.isoformat()]
    prev = {d for d in ((end - dt.timedelta(days=i)).isoformat() for i in range(7, 14)) if d >= DATA_START.isoformat()}
    daily = rows("history/r8_daily.csv")
    routes = rows("history/r8_routes_daily.csv")
    w, p = period(daily, routes, set(week)), period(daily, routes, prev)
    if not w["sched"]:
        sys.exit("No figures for last week yet; nothing to post.")
    per = {}
    for r in routes:
        if r["date"] in week:
            a = per.setdefault(r["route"], [0, 0])
            a[0] += n(r["scheduled"]); a[1] += n(r["cancelled"])
    worst = sorted(((rt, c, sc) for rt, (sc, c) in per.items() if c and sc >= 20),
                   key=lambda x: (-x[1], -x[1] / x[2]))[:3]
    days = {r["date"]: r for r in daily if r["date"] in week and n(r["scheduled"])}
    bad_day = max(days.values(), key=lambda r: n(r["cancelled"]) / n(r["scheduled"]), default=None)
    first = dt.date.fromisoformat(w["first"] or week_all[-1])
    heads_up = (f"📊 Heads up: we've only been collecting data since Fri {DATA_START.strftime('%-d %b')}, so this review "
                f"covers {w['days']} days. Full weeks from next Monday.") if week_all[-1] < DATA_START.isoformat() <= week_all[0] else ""
    when = f"{first.strftime('%-d %b')} – {end.strftime('%-d %b %Y')}"
    partial = f" ({w['days']} days tracked)" if w["days"] < 7 else ""
    change = ""
    if p["days"] == 7 and w["days"] == 7 and p["sched"]:
        diff = 100 * w["cxl"] / w["sched"] - 100 * p["cxl"] / p["sched"]
        change = ("📈 Worse than the week before" if diff > 0.2 else "📉 Better than the week before" if diff < -0.2 else "↔️ Similar to the week before")
    on = f", {pct(w['on'], w['obs'])} on time" if w["obs"] >= 300 else ""
    mood = tone(w, end, (WEEK_VERY_BAD_LINES, WEEK_BAD_LINES, WEEK_LATE_LINES))
    bd = (f"📆 Worst day: {dt.date.fromisoformat(bad_day['date']).strftime('%A')} "
          f"({n(bad_day['cancelled'])} cancelled, about {one_in(n(bad_day['cancelled']), n(bad_day['scheduled']))} trips)") if bad_day and n(bad_day["cancelled"]) else ""
    wkend = {d for d in week if dt.date.fromisoformat(d).weekday() >= 5}
    prev_we = {(dt.date.fromisoformat(d) - dt.timedelta(weeks=i)).isoformat() for d in wkend for i in range(1, 9)}
    we, pwe = period(daily, routes, wkend), period(daily, routes, prev_we)
    weekend = ""
    if we["sched"]:
        weekend = f"Weekend: {we['cxl']:,} cancelled (about {one_in(we['cxl'], we['sched'])} trips)"
        if pwe["sched"]:
            weekend += f", vs about {one_in(pwe['cxl'], pwe['sched'])} on other weekends"
    text = "\n".join(
        [f"🗓️ Northern Beaches buses – week in review 🚍 {when}{partial}", ""]
        + ([heads_up, ""] if heads_up else [])
        + ([mood, ""] if mood else [])
        + [f"🚌 Last week: {w['cxl']:,} cancelled (about {one_in(w['cxl'], w['sched'])} trips){on}"]
        + ([change] if change else [])
        + ([bd] if bd else [])
        + (["🏖️ " + weekend] if weekend else [])
        + ([f"🚩 Most cancelled routes: " + ", ".join(f"{rt} ({c}{' cancelled' if i == 0 else ''})" for i, (rt, c, _) in enumerate(worst))] if worst else [])
        + ["", "💬 " + __import__("random").Random(f"wk-{end}").choice(__import__("reel_v2").QUESTIONS),   # easy question (27 Dec 2026)
           (f"📤 Know someone who catches the {worst[0][0]}? Send them this." if worst else
            "📤 Know someone who catches a Beaches bus? Send them this.")]
        + ["",
           "ℹ️ Keolis Region 8 only. School & charter services excluded.",
           FOLLOW_WEEKLY])
    by_day = {r["date"]: r for r in daily if r["date"] in week}
    chart = []
    for d in reversed(week_all):
        r = by_day.get(d)
        sc = n(r["scheduled"]) if r else 0
        chart.append((dt.date.fromisoformat(d).strftime("%a"), n(r["cancelled"]) if sc else None,
                      n(r["cancelled"]) / sc if sc else 0))
    return {"when": when + partial, "total": w, "worst": worst, "bad_day": bd, "change": change, "text": text,
            "score": rating(w)[0], "days": chart, "weekend": weekend,
            "record": w["days"] == 7 and record_week(daily, end, w["cxl"])}


def like_for_like(day, daily, routes):
    """Compare a day with similar days: weekends vs previous same weekend days (up to 8), weekdays vs the
    last 4 weeks of weekdays. Returns (label, text, colour) or None if there's nothing to compare with yet."""
    if day.weekday() >= 5:
        pool = {(day - dt.timedelta(weeks=i)).isoformat() for i in range(1, 9)}
        label = "VS OTHER " + day.strftime("%A").upper() + "S"
    else:
        pool = {(day - dt.timedelta(days=i)).isoformat() for i in range(1, 29)
                if (day - dt.timedelta(days=i)).weekday() < 5}
        label = "VS USUAL WEEKDAY"
    d, p = period(daily, routes, {day.isoformat()}), period(daily, routes, pool)
    if not d["sched"] or not p["sched"]:
        return None
    now_f, avg_f = 100 * d["cxl"] / d["sched"], 100 * p["cxl"] / p["sched"]
    avg = f"usually {one_in(p['cxl'], p['sched'])}"
    if now_f - avg_f > 0.3:
        return label, f"Worse \u25b2 ({avg})", "#d62d20"
    if now_f - avg_f < -0.3:
        return label, f"Better \u25bc ({avg})", "#2e9e3e"
    return label, f"About usual ({avg})", "#0f2747"


def ticket_no(day):
    """Running ticket number: No. 001 = 27 Nov 2026 (first full day tracked), +1 a day."""
    return f"{(day - DATA_START).days + 1:03d}"


def range_label(today, days=7):
    """Label for a 'last N days' figure with its dates: 'Last 7 days (28 Nov – 4 Dec)',
    or 'Since 27 Nov (4 days)' while there's less than N days of data."""
    start = today - dt.timedelta(days=days - 1)
    if start < DATA_START:
        k = (today - DATA_START).days + 1
        return f"Since {DATA_START.strftime('%-d %b')} ({k} day{'' if k == 1 else 's'})"
    return f"Last {days} days ({start.strftime('%-d %b')} – {today.strftime('%-d %b')})"


def card_data(day=None):
    """Figures for the daily image (tools/card_styles.py). day: 'YYYY-MM-DD', default today."""
    now = dt.datetime.now(SYD)
    today = dt.date.fromisoformat(day) if day else now.date()
    daily = rows("history/r8_daily.csv")
    routes = rows("history/r8_routes_daily.csv")
    d = period(daily, routes, {today.isoformat()})
    w = period(daily, routes, {(today - dt.timedelta(days=i)).isoformat() for i in range(7)})
    pk = d["peak"]
    score = rating(d)[0] if d["sched"] else 0
    name, col = RATINGS[min(int(score), 4)]
    return {"when": today.strftime("%A %-d %B %Y"), "at": grabbed_at(now) if not day else "5:30 pm",
            "ticket_no": ticket_no(today), "wk_label": range_label(today),
            "cxl": d["cxl"], "sched": d["sched"], "cxl_pct": one_in(d["cxl"], d["sched"]),
            "cxl_f": d["cxl"] / d["sched"] if d["sched"] else 0,
            "on_pct": 100 * d["on"] / d["obs"] if d["obs"] >= 100 else None, "obs": d["obs"],
            "am": (one_in(pk["am_cancelled"], pk["am_scheduled"]), pk["am_cancelled"]),
            "pm": (one_in(pk["pm_cancelled"], pk["pm_scheduled"]), pk["pm_cancelled"]),
            "worst": d["worst"], "wk_cxl": w["cxl"], "wk_pct": one_in(w["cxl"], w["sched"]),
            "wk_f": w["cxl"] / w["sched"] if w["sched"] else 0,
            "wk_on": pct(w["on"], w["obs"]) if w["obs"] >= 300 else "", "wk_on_f": w["on"] / w["obs"] if w["obs"] >= 300 else 0,
            "score": score, "rating": name, "rcol": col, "vs": like_for_like(today, daily, routes),
            "ghosts": 0 if day or not DAILY_GHOSTS else ghost_info()[0],
            "record": record_day(daily, today, d["cxl"])}


def draw_weekly_new(f, path, ref=""):
    t = f["total"]
    strip = lambda s: re.sub(r"^[^\w(]+", "", s) if s else ""
    W = {"when": f["when"], "total": t, "score": f["score"], "worst": f["worst"], "pct": one_in(t["cxl"], t["sched"]),
         "on": pct(t["on"], t["obs"]) if t["obs"] >= 300 else "", "bad_day": strip(f["bad_day"]), "change": strip(f["change"]),
         "days": f.get("days"), "weekend": f.get("weekend"), "ref": ref, "record": f.get("record", False),
         "posted": dt.datetime.now(SYD).strftime("%A %-d %B %Y") + " · " + grabbed_at(dt.datetime.now(SYD))}
    card_styles.draw_weekly(W, path, dt.datetime.now(SYD).date())
    return W


def draw_weekly(f, path):
    im = Image.new("RGB", (1080, 1080), "#0f2747")
    d = ImageDraw.Draw(im)
    d.text((70, 70), "Week in review", font=font(56, True), fill="white")
    d.text((70, 140), "Keolis Northern Beaches", font=font(32), fill="#9fc3f0")
    d.text((70, 178), f["when"], font=font(26), fill="#9fc3f0")
    draw_dial(im, 912, 128, 80, f["score"], "Last week")
    t = f["total"]
    d.rounded_rectangle((60, 215, 1020, 420), radius=24, fill="#16335c")
    d.text((95, 240), "Last week", font=font(36, True), fill="#9fc3f0")
    d.text((92, 290), f"{t['cxl']:,}", font=font(96, True), fill="white")
    x = 110 + d.textlength(f"{t['cxl']:,}", font=font(96, True))
    d.text((x, 310), "cancelled", font=font(36), fill="white")
    d.text((x, 355), f"{one_in(t['cxl'], t['sched'])} trips cancelled", font=font(30), fill="#cfe0f5")
    if t["obs"] >= 300:
        on = pct(t["on"], t["obs"])
        d.text((1000 - d.textlength(on, font=font(52, True)), 295), on, font=font(52, True), fill="white")
        d.text((1000 - d.textlength("on time", font=font(28)), 360), "on time", font=font(28), fill="#cfe0f5")
    y = 450
    for line in (f["bad_day"], f["change"]):
        if line:
            d.text((70, y), re.sub(r"^[^\w(]+", "", line), font=font(32), fill="#cfe0f5")
            y += 50
    y += 15
    if f["worst"]:
        d.text((70, y), "Most cancelled routes", font=font(32, True), fill="#9fc3f0")
        y += 55
        top = max(c for _, c, _ in f["worst"])
        for rt, c, sc in f["worst"]:
            d.rounded_rectangle((60, y, 1020, y + 95), radius=20, fill="#16335c")
            d.text((90, y + 18), rt, font=font(48, True), fill="white")
            d.rounded_rectangle((300, y + 27, 300 + max(int(420 * c / top), 8), y + 68), radius=8, fill="#e8a33d")
            lab = f"{c}  ({one_in(c, sc)})"
            d.text((1000 - d.textlength(lab, font=font(32, True)), y + 28), lab, font=font(32, True), fill="white")
            y += 108
    d.text((70, 970), "Keolis Region 8 only · School & charter excluded · Data: TfNSW", font=font(26), fill="#6f8fb8")
    d.text((70, 1010), SITE.replace("https://", "").rstrip("/"), font=font(24), fill="#6f8fb8")
    im.save(path, "PNG", optimize=True)


def font(size, bold=False):
    p = f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf"
    return ImageFont.truetype(p, size) if os.path.exists(p) else ImageFont.load_default(size)


def draw_card(f, path):
    im = Image.new("RGB", (1080, 1080), "#0f2747")
    d = ImageDraw.Draw(im)
    d.text((70, 70), "Northern Beaches buses", font=font(52, True), fill="white")
    d.text((70, 140), f"Keolis cancellations · {f['short']}", font=font(34), fill="#9fc3f0")
    d.text((70, 182), f"Figures as at {f['at']}", font=font(26), fill="#9fc3f0")
    draw_dial(im, 912, 128, 80, f["score"], "Today")
    y = 215 + 115 * (3 - len(f["blocks"]))   # centre when the 30-day box is hidden
    for label, p, note in f["blocks"]:
        d.rounded_rectangle((60, y, 1020, y + 205), radius=24, fill="#16335c")
        d.text((95, y + 25), label, font=font(36, True), fill="#9fc3f0")
        if note:
            d.text((95 + d.textlength(label, font=font(36, True)) + 18, y + 33), note, font=font(26), fill="#6f8fb8")
        d.text((92, y + 75), f"{p['cxl']:,}", font=font(96, True), fill="white")
        x = 110 + d.textlength(f"{p['cxl']:,}", font=font(96, True))
        d.text((x, y + 95), "cancelled", font=font(36), fill="white")
        d.text((x, y + 140), f"{one_in(p['cxl'], p['sched'])} trips cancelled", font=font(30), fill="#cfe0f5")
        if p["obs"] >= 100:
            on = f"{pct(p['on'], p['obs'])}"
            d.text((1000 - d.textlength(on, font=font(52, True)), y + 80), on, font=font(52, True), fill="white")
            d.text((1000 - d.textlength("on time", font=font(28)), y + 145), "on time", font=font(28), fill="#cfe0f5")
        y += 230
    if f["worst"]:
        d.text((70, 915), f"Most cancelled route this week: {f['worst'][0]} ({f['worst'][1]})", font=font(32), fill="#cfe0f5")
    d.text((70, 970), "Keolis Region 8 only · School & charter excluded · Data: TfNSW", font=font(26), fill="#6f8fb8")
    d.text((70, 1010), SITE.replace("https://", "").rstrip("/"), font=font(24), fill="#6f8fb8")
    im.save(path, "PNG", optimize=True)


def draw_story(D, path):
    """1080x1920 portrait story card: yesterday's result + rating dial. Light and simple to read on a phone."""
    W, H = 1080, 1920
    im = Image.new("RGB", (W, H), "#ffffff")
    top, bot = (126, 196, 240), (238, 247, 255)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    navy, grey = "#0f2747", "#4a5f7a"
    c = lambda txt, y, f, col: d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=col)
    c("Good morning, Beaches", 170, font(64, True), navy)
    c(f"How the buses went {D['short_day']}", 260, font(40), grey)
    d.rounded_rectangle((90, 360, 990, 830), radius=40, fill="#0f2747")
    draw_dial(im, W // 2, 660, 230, D["score"], "Yesterday")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((90, 880, 990, 1380), radius=40, fill="white")
    c(f"{D['cxl']:,}", 920, font(150, True), navy)
    c(f"buses cancelled ({D['cxl_pct']})", 1100, font(44), grey)
    if D.get("on_pct") is not None:
        c(f"{D['on_pct']:.0f}% ran on time", 1180, font(44, True), navy)
    if D.get("worst"):
        c(f"Worst route: {D['worst'][0]} ({D['worst'][1]} cancelled)", 1265, font(36), grey)
    c("Live status all day:", 1490, font(44, True), navy)
    c("nbbuswatch.github.io", 1555, font(52, True), "#1565c0")
    c("Follow the page for daily updates", 1680, font(40), navy)
    c("Keolis Region 8 only · School & charter excluded · Data: TfNSW", 1830, font(26), grey)
    im.save(path, "PNG", optimize=True)


def post_story(image_path):
    """Upload the image unpublished, then publish it as a Page story (stories last 24 hours)."""
    global LAST_ERROR
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    with open(image_path, "rb") as fh:
        r = requests.post(f"{FB_API}/{page}/photos", data={"published": "false", "access_token": token},
                          files={"source": ("story.png", fh, "image/png")}, timeout=60)
    if r.status_code < 400:
        global LAST_PHOTO
        LAST_PHOTO = r.json().get("id")
        try:   # data/social/ig_only.txt holding today's date: skip the Facebook story, Instagram only (one-off tests)
            with open(os.path.join(OUT_DIR, "ig_only.txt")) as fh:
                if fh.read().strip() == dt.datetime.now(SYD).date().isoformat():
                    print("Facebook story skipped (ig_only today)")
                    return True
        except OSError:
            pass
        r = requests.post(f"{FB_API}/{page}/photo_stories",
                          data={"photo_id": r.json().get("id", ""), "access_token": token}, timeout=60)
    if r.status_code >= 400:
        LAST_ERROR = re.sub(r"access_token=[^&\s]+", "access_token=***", r.text[:300])
        print("Facebook story error:", LAST_ERROR)
        return False
    print("Facebook: story posted")
    return True


def post_story_video(mp4):
    """11 Dec 2026: 7am story as a short video with music on the Facebook Page (video_stories, 3-step upload).
    True if posted; False if it clearly didn't (caller posts the still instead)."""
    global LAST_ERROR
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    try:
        with open(os.path.join(OUT_DIR, "ig_only.txt")) as fh:
            if fh.read().strip() == dt.datetime.now(SYD).date().isoformat():
                print("Facebook story skipped (ig_only today)")
                return True
    except OSError:
        pass
    try:
        r = requests.post(f"{FB_API}/{page}/video_stories", data={"upload_phase": "start", "access_token": token}, timeout=60)
        j = r.json() if r.status_code < 400 else {}
        vid, url = j.get("video_id"), j.get("upload_url")
        if not vid:
            LAST_ERROR = "FB video story start: " + re.sub(r"access_token=[^&\s]+", "access_token=***", r.text[:200])
            return False
        url = url or f"https://rupload.facebook.com/video-upload/{FB_API.rsplit('/', 1)[-1]}/{vid}"
        size = os.path.getsize(mp4)
        with open(mp4, "rb") as fh:
            u = requests.post(url, headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)},
                              data=fh.read(), timeout=180)
        if u.status_code >= 400:
            LAST_ERROR = "FB video story upload: " + u.text[:200]
            return False
        r = requests.post(f"{FB_API}/{page}/video_stories", data={"upload_phase": "finish", "video_id": vid,
                          "access_token": token}, timeout=120)
        if r.status_code >= 400 or not r.json().get("success", True):
            LAST_ERROR = "FB video story finish: " + r.text[:200]
            return False
    except (requests.RequestException, ValueError, OSError) as exc:
        LAST_ERROR = f"FB video story: {type(exc).__name__}"
        return False
    print("Facebook: video story posted (music:", card_styles.LAST_TRACK or "?", ")")
    return True


def post_instagram_story_video(mp4):
    """Instagram story as the same short video (resumable upload). True if published; result in IG_RESULT."""
    global IG_RESULT
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    try:
        r = requests.get(f"{FB_API}/{page}", params={"fields": "instagram_business_account", "access_token": token}, timeout=30)
        ig = (r.json().get("instagram_business_account") or {}).get("id") if r.status_code < 400 else None
        if not ig:
            IG_RESULT = "story skipped: Instagram not linked"
            return False
        r = requests.post(f"{FB_API}/{ig}/media", data={"media_type": "STORIES", "upload_type": "resumable",
                          "access_token": token}, timeout=60)
        if r.status_code >= 400:
            IG_RESULT = "video story failed: " + diagnose(r.status_code, r.text)[1]
            return False
        cid = r.json().get("id")
        size = os.path.getsize(mp4)
        with open(mp4, "rb") as fh:
            u = requests.post(f"https://rupload.facebook.com/ig-api-upload/{FB_API.rsplit('/', 1)[-1]}/{cid}",
                              headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)},
                              data=fh.read(), timeout=180)
        if u.status_code >= 400:
            IG_RESULT = "video story upload failed: " + diagnose(u.status_code, u.text)[1]
            return False
        import time
        for _ in range(36):
            st = requests.get(f"{FB_API}/{cid}", params={"fields": "status_code,status", "access_token": token}, timeout=30).json()
            if st.get("status_code") == "FINISHED":
                break
            if st.get("status_code") in ("ERROR", "EXPIRED"):
                IG_RESULT = f"video story failed: Instagram couldn't process it ({st.get('status', '')[:100]})"
                return False
            time.sleep(5)
        r = requests.post(f"{FB_API}/{ig}/media_publish", data={"creation_id": cid, "access_token": token}, timeout=60)
        if r.status_code >= 400:
            IG_RESULT = "video story failed: " + diagnose(r.status_code, r.text)[1]
            return False
        IG_RESULT = f"ok (video story, music: own track {card_styles.LAST_TRACK or ''})".strip()
        print("Instagram: video story posted")
        return True
    except (requests.RequestException, ValueError, KeyError, OSError) as exc:
        IG_RESULT = f"video story failed: {type(exc).__name__}"
        return False


def story_figures():
    yday = (dt.datetime.now(SYD).date() - dt.timedelta(days=1))
    D = card_data(yday.isoformat())
    if not D["sched"]:
        sys.exit("No figures for yesterday; no story.")
    D["short_day"] = yday.strftime("on %A %-d %b %Y")
    row = next((r for r in rows("history/r8_daily.csv") if r["date"] == yday.isoformat()), None)
    if row and n(row.get("longest_gap_min")) >= 30 and row.get("longest_gap_route"):
        g = n(row["longest_gap_min"])
        D["gap"] = (f"{g // 60}h {g % 60:02d}m" if g >= 60 else f"{g} min") + " \u00b7 " + row["longest_gap_route"].split(" to ")[0]
    # Yesterday's suspected ghost buses (Keolis only), from the daily record: live.json only holds today
    gr = next((r for r in rows("history/ghosts_daily.csv") if r["date"] == yday.isoformat()), None)
    if DAILY_GHOSTS and gr and n(gr.get("ghosts")):
        D["ghosts"] = n(gr["ghosts"])
        since = gr.get("since") or ""
        D["ghost_since"] = fmt_time(since) if since > "05:30" else ""
    return D


MORNING_END = "12:00"   # 25 Dec 2026: "this morning" on the story = now until midday


def morning_figures(now=None, live_path=None):
    """Morning story (6:45am, reworked 25 Dec 2026 at the owner's ask): leads with the routes that already have
    trips cancelled for the rest of the morning (route numbers and counts only, never a trip time), then the
    buses that ran in the last hour and the share on time, then one small line on yesterday.
    Returns None if live data isn't today's. now / live_path are only for test renders."""
    now = now or dt.datetime.now(SYD)
    try:
        L = load_json(live_path or os.path.join(DATA, "live.json"))
        upd = dt.datetime.fromisoformat(L["updated"]).astimezone(SYD)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if L.get("date") != now.date().isoformat() or now - upd > dt.timedelta(minutes=30):
        return None   # collector behind: don't present stale figures as "right now"
    lst = lambda v: v if isinstance(v, list) else []
    dic = lambda v: v if isinstance(v, dict) else {}
    hm = upd.strftime("%H:%M")
    due, cxl_due = n(L.get("scheduled")), n(L.get("count_due"))
    cx = sorted(lst(L.get("trips")), key=lambda t: t.get("start_time", ""))
    ahead = [t for t in cx if t.get("start_time", "") > hm]
    am_ahead = sum(1 for t in ahead if "06:00" <= t["start_time"] < "09:00")
    by_route = {}
    for t in ahead:
        by_route.setdefault(t.get("route", "?"), []).append(t["start_time"])
    worst = sorted(by_route.items(), key=lambda kv: (-len(kv[1]), kv[1][0]))[:3]
    ahead_lines = []
    for r, ts in worst:
        times = ", ".join(fmt_time(x) for x in ts[:4]) + (f" +{len(ts) - 4} more" if len(ts) > 4 else "")
        ahead_lines.append((f"ROUTE {r}", times))
    lh = dic(L.get("last_hour"))
    # Missing data is left blank, never shown as a partial figure (Trappy, 15 Dec 2026): same tests as the site.
    lh_ok = n(lh.get("observed")) >= 0.8 * max(1, n(lh.get("scheduled")) - n(lh.get("cancelled")))
    day_ok = n(L.get("observed")) >= 0.9 * max(1, n(L.get("scheduled")) - n(L.get("count")))
    p = {"sched": n(lh.get("scheduled")), "cxl": n(lh.get("cancelled")), "obs": n(lh.get("observed")) if lh_ok else 0,
         "on": n(lh.get("ontime")), "peak": {}}
    score = rating(p)[0] if p["sched"] else 0
    name, col = RATINGS[min(int(score), 4)]
    gaps = [g for g in lst(L.get("gaps")) if g.get("to", "") <= hm]
    gap = ""
    if gaps:
        g = max(gaps, key=lambda g: n(g.get("gap_min")))
        if n(g.get("gap_min")) >= 30:
            gap = f"{g['route']} · {fmt_time(g['from'])}–{fmt_time(g['to'])} ({n(g['gap_min'])} min)"
    yday = now.date() - dt.timedelta(days=1)
    Y = card_data(yday.isoformat())
    yline = ""
    if Y["sched"]:
        yline = (f"Yesterday ({yday.strftime('%a %-d %b')}, all day): {Y['cxl']:,} cancelled "
                 f"({Y['cxl_pct']} trips) · {Y['rating']}")
    # 25 Dec 2026: cancellations ahead this morning, grouped by route (most first), plus a count for after midday
    am = [t for t in ahead if t["start_time"] < MORNING_END]
    am_routes = sorted(Counter(t.get("route", "?") for t in am).items(), key=lambda kv: (-kv[1], route_key(kv[0])))
    lh_ran = max(0, p["sched"] - p["cxl"])
    lh_on = n(lh.get("ontime")) * 100 / n(lh.get("observed")) if lh_ok and n(lh.get("observed")) >= 20 else None
    ysmall = ""
    if Y["sched"]:
        ysmall = (f"Yesterday ({yday.strftime('%a %-d %b')}): {Y['cxl']:,} cancelled"
                  + (f", about {one_in(Y['cxl'], Y['sched'])} trips" if Y["cxl"] else ", none all day"))
    return {"mode": "morning", "am_total": len(am), "am_routes": am_routes, "pm_ahead": len(ahead) - len(am),
            "lh_ran": lh_ran, "lh_on_pct": lh_on, "ysmall": ysmall, "hm": hm, "at": upd.strftime("%-I:%M%p").lower(), "day": now.strftime("%A %-d %b %Y"),
            "ticket_no": ticket_no(now.date()), "due": due, "cxl_due": cxl_due,
            "on_pct": n(L.get("ontime")) * 100 / n(L.get("observed")) if day_ok and n(L.get("observed")) >= 30 else None,
            "obs": n(L.get("observed")), "gap": gap, "ghosts": n(L.get("ghost_count")) if DAILY_GHOSTS else 0,
            "ghost_since": fmt_time(L["ghost_since"]) if L.get("ghost_since") else "",
            "ahead": len(ahead), "am_ahead": am_ahead, "am_ahead_open": hm < "09:00", "ahead_lines": ahead_lines,
            "lh_sched": p["sched"], "lh_cxl": p["cxl"], "score": score, "rating": name, "rcol": col,
            "yline": yline, "yesterday": {k: Y[k] for k in ("cxl", "sched", "cxl_pct", "rating")}}


def route_key(r):
    """Sort route names as numbers first (100 before 1000), letters after: 100, 144, 160X, B1, E65."""
    m = re.match(r"(\d+)", r)
    return (0, int(m.group(1)), r) if m else (1, 0, r)


def fmt_time(hhmm):
    h, m = map(int, hhmm.split(":")[:2])
    h %= 24
    return f"{h % 12 or 12}:{m:02d}{'am' if h < 12 else 'pm'}"


def record_day(daily, today, cxl):
    """True if today's cancelled count beats every earlier full day since tracking began (needs 7+ earlier days).
    Drives the record face (steam + screaming) on the Reel. Added 11 Dec 2026."""
    prev = [n(r["cancelled"]) for r in daily
            if DATA_START.isoformat() <= r["date"] < today.isoformat() and n(r["scheduled"])]
    return len(prev) >= 7 and cxl > max(prev)


def record_week(daily, end, cxl):
    """True if this Mon-Sun week's cancelled count beats every earlier full Mon-Sun week since tracking began."""
    tot = {}
    for r in daily:
        d = dt.date.fromisoformat(r["date"])
        if DATA_START <= d and n(r["scheduled"]):
            mon = d - dt.timedelta(days=d.weekday())
            a = tot.setdefault(mon, [0, 0])
            a[0] += n(r["cancelled"]); a[1] += 1
    this_mon = end - dt.timedelta(days=6)
    prev = [c for mon, (c, k) in tot.items() if mon < this_mon and k == 7]
    return bool(prev) and cxl > max(prev)


RECORDS = os.path.join(DATA, "history", "records.csv")   # 11 Dec 2026: every new worst day / week, logged


def log_records(now):
    """Once a day, after the day is over: if yesterday (or, on Mondays, last Mon-Sun week) set a new worst
    cancellation record since tracking began, add it to data/history/records.csv. Returns True if it wrote."""
    daily = rows("history/r8_daily.csv")
    have = set()
    if os.path.exists(RECORDS):
        have = {(r["type"], r["period"]) for r in rows("history/records.csv")}
    out = []
    y = now.date() - dt.timedelta(days=1)
    by = {r["date"]: r for r in daily}
    if y.isoformat() in by and ("day", y.isoformat()) not in have:
        c = n(by[y.isoformat()]["cancelled"])
        if record_day(daily, y, c):
            prev = max((n(r["cancelled"]), r["date"]) for r in daily
                       if DATA_START.isoformat() <= r["date"] < y.isoformat() and n(r["scheduled"]))
            out.append({"type": "day", "period": y.isoformat(), "cancelled": c, "scheduled": n(by[y.isoformat()]["scheduled"]),
                        "previous_worst": prev[0], "previous_period": prev[1]})
    if now.weekday() == 0:
        end = y
        wk = [(end - dt.timedelta(days=i)).isoformat() for i in range(7)]
        if all(d in by for d in wk) and ("week", wk[-1]) not in have:
            c = sum(n(by[d]["cancelled"]) for d in wk)
            if record_week(daily, end, c):
                out.append({"type": "week", "period": wk[-1], "cancelled": c, "scheduled": sum(n(by[d]["scheduled"]) for d in wk),
                            "previous_worst": "", "previous_period": ""})
    if not out:
        return False
    new = not os.path.exists(RECORDS)
    with open(RECORDS, "a", newline="") as fh:
        w = csv.DictWriter(fh, ["type", "period", "cancelled", "scheduled", "previous_worst", "previous_period", "logged_at"])
        if new:
            w.writeheader()
        for r in out:
            w.writerow({**r, "logged_at": now.isoformat(timespec="minutes")})
    print("Record logged:", out)
    return True


def worst_since(daily, today):
    """'Thu 27 Nov' = last day that was as bad as today; '' if that was yesterday; 'start' if never."""
    rate = lambda r: n(r["cancelled"]) / n(r["scheduled"]) if n(r["scheduled"]) else 0
    rows_ = sorted((r for r in daily if DATA_START.isoformat() <= r["date"] <= today.isoformat() and n(r["scheduled"])),
                   key=lambda r: r["date"])
    if not rows_ or rows_[-1]["date"] != today.isoformat():
        return ""
    t = rate(rows_[-1])
    for r in reversed(rows_[:-1]):
        if rate(r) >= t:
            d = dt.date.fromisoformat(r["date"])
            return "" if d == today - dt.timedelta(days=1) else d.strftime("%a %-d %b")
    return "start" if len(rows_) > 2 else ""


def daily_text():
    """Text for the daily Facebook post (posted with the day's image every day).
    Leads with the interesting bit (biggest wait, worst route), short one-liner on quiet days.
    Returns (text, big) where big=True means a really bad day (level 3+)."""
    f = figures()
    now = dt.datetime.now(SYD)
    today = now.date()
    daily = rows("history/r8_daily.csv")
    routes = rows("history/r8_routes_daily.csv")
    d = period(daily, routes, {today.isoformat()})
    w = period(daily, routes, {(today - dt.timedelta(days=i)).isoformat() for i in range(7)})
    lvl = int(rating(d)[0])
    when, at = today.strftime("%a %-d %b"), f["at"]
    today_line = (f"{d['cxl']:,} cancelled so far (about {one_in(d['cxl'], d['sched'])} trips)" if d["cxl"]
                  else "no trips cancelled so far 🙌")
    tail = ["", f"👉 Live times: {SITE}", FOLLOW]
    global HOOK, QUESTION, WEATHER
    WEATHER = weather.now()
    wx = [f"{WEATHER['emoji']} Weather: {WEATHER['label']}"] if WEATHER and WEATHER["kind"] != "fine" else []
    QUESTION = question_line(today, d, routes, {today.isoformat()}) if lvl == 0 else ""
    if lvl == 0:   # quiet day: keep it short so bad days stand out
        HOOK = pick_hook(today, d, "", None, None, daily, routes, quiet=True)
        gl = ghost_info()[1] if DAILY_GHOSTS else ""
        text = "\n".join([f"✅ A quiet one on the Beaches buses today ({when}, as at {at}): {today_line}."] + (["", gl] if gl else [])
                         + ([pl] if (pl := planned_line(today)) else []) + (["", *wx] if wx else []) + ["", QUESTION] + tail)
        return text, False
    try:
        gaps = [g for g in (load_json(os.path.join(DATA, "live.json")).get("gaps") or []) if g.get("gap_min")]
    except (OSError, ValueError):
        gaps = []
    g = max(gaps, key=lambda g: g["gap_min"], default=None)
    wt = worst_tied(Counter({r["route"]: n(r["cancelled"]) for r in routes if r["date"] == today.isoformat()}))
    rt = [wt] if wt else []
    lead = []
    if g and g["gap_min"] >= 30:
        usual = f", when it's normally every {round(g['normal_min'])} min" if g.get("normal_min") else ""
        lead.append(f"⏳ Longest wait: {g['gap_min']} min for a {g['route']} to {g['headsign']}{usual}.")
    if rt and rt[0][1] >= 3:
        lead.append(f"🚩 Worst route: {rt[0][0]}, with {rt[0][1]} trips cancelled." if "&" not in rt[0][0]
                    else f"🚩 Worst routes: {rt[0][0]}, with {rt[0][1]} trips cancelled each.")
    if DAILY_GHOSTS and ghost_info()[0]:
        lead.append(ghost_info()[1])
    since = worst_since(daily, today) if lvl >= 2 else ""
    HOOK = pick_hook(today, d, since, g, rt[0] if rt else None, daily, routes)
    head = f"🚍 {when}, as at {at}: {today_line}"
    if "since" in HOOK.lower():   # the hook already says it
        head += "."
    elif since == "start":
        head += f". The worst day since we started tracking on {DATA_START.strftime('%-d %b')}."
    elif since:
        head += f". The worst day since {since}."
    else:
        head += "."
    mood = tone(d, today)
    week = f"📅 Last 7 days: {w['cxl']:,} cancelled (about {one_in(w['cxl'], w['sched'])} trips)."
    QUESTION = question_line(today, d, routes, {today.isoformat()}, rt[0] if rt and rt[0][1] >= 3 else None,
                             g if g and g["gap_min"] >= 30 else None)
    pl = planned_line(today)
    text = "\n".join([f"🚨 {HOOK}", ""] + ([mood, ""] if mood else []) + [head, ""] + lead + ([""] if lead else []) + [week]
                      + ([pl] if pl else []) + wx + ["", QUESTION] + tail)
    return text, lvl >= 3


def planned_line(today):
    """One short line when TfNSW took trips off for a planned event / road closure today (not counted), else ""."""
    try:
        live = load_json(os.path.join(DATA, "live.json"))
    except (OSError, ValueError):
        return ""
    k = live.get("planned_due") or 0
    if live.get("date") != today.isoformat() or not k:
        return ""
    why = {"new year's eve": "New Year's Eve", "special event": "a special event", "road closure": "road closures",
           "roadworks": "roadworks"}
    rs = [why.get(r.lower(), r.lower()) for r in (live.get("planned_reasons") or [])][:2]
    return (f"🚧 Not counted: {k} trip{'s' if k != 1 else ''} taken off for {' and '.join(rs) or 'a planned event'}, "
            f"as announced by Transport for NSW.")


WEATHER = None   # 11 Dec 2026: weather at post time (tools/weather.py), context only
QUESTION = ""   # 11 Dec 2026: one question line in the daily caption to get comments going


def worst_late_route(routes, dates, min_obs=20):
    """(route, late, observed) with the highest share of late trips over the dates, or None."""
    agg = {}
    for r in routes:
        if r["date"] in dates:
            a = agg.setdefault(r["route"], [0, 0])
            a[0] += n(r["late"]); a[1] += n(r["observed"])
    c = [(rt, l, o) for rt, (l, o) in agg.items() if o >= min_obs and l]
    return max(c, key=lambda x: (x[1] / x[2], x[1]), default=None)


def question_line(today, p, routes, dates, worst=None, gap=None, weekly=False):
    """A question for the comments, aimed at what actually went wrong in the period (11 Dec 2026, owner's call):
    mostly cancellations -> the most-cancelled route; mostly late running -> the route most often late;
    a long wait -> that route; good service -> a general question. Wording rotates by day (13 Dec 2026: more
    wordings per kind, so the same line comes round less often)."""
    i = today.toordinal()
    when = "last week" if weekly else "today"
    lvl, why = rating(p) if p["sched"] else (0, "cxl")
    late = worst_late_route(routes, dates, 50 if weekly else 20) if lvl >= 1 and why == "late" else None
    if late:
        r = late[0]
        opts = [f"💬 Was your {r} running late {when}? How late? Tell us below 👇",
                f"💬 {r} riders, how late was your bus {when}? Drop it in the comments 👇",
                f"💬 Did a late {r} make you late {when}? Tell us below 👇",
                f"💬 Did the {r} keep you waiting {when}? What time was it due? 👇",
                f"💬 Was the {r} late for you {when}? Which stop? 👇"]
    elif lvl >= 1 and worst and "&" not in str(worst[0]):
        r = worst[0]
        opts = [f"💬 Did a cancelled {r} leave you stranded {when}? What time? 👇",
                f"💬 Was your {r} cancelled {when}? Tell us when 👇",
                f"💬 {r} riders, did you get caught by a cancellation {when}? Comment below 👇",
                f"💬 Did the {r} get you {when}? What time? 👇",
                f"💬 Who missed out on a {r} {when}? Tell us where you were waiting 👇"]
    elif lvl >= 1 and gap:
        r = gap["route"]
        opts = [f"💬 Were you stuck waiting on that {r}? How long? Tell us below 👇",
                f"💬 Did that long {r} gap hit you {when}? Drop it in the comments 👇",
                f"💬 Did the {r} leave you waiting {when}? What time? 👇"]
    else:
        opts = [f"💬 How was your bus {when}? Tell us below 👇",
                f"💬 Which route did you catch {when}, and was it on time? 👇",
                f"💬 Any bus dramas {when}, or a smooth run? Let us know 👇"]
    return opts[i % len(opts)]


HOOK = ""   # the day's one-line hook (7 Dec 2026): first line of the captions and the Reel's opening banner


def hook_line(d, since, gap, worst):
    """The single most striking fact of the day, short enough to read in the first second of the Reel.
    Same figures as the post below it (no new claims). Order: worst day since X, long wait, worst route, total."""
    if since == "start":
        return "Worst day on the Beaches buses since tracking began"
    if since:
        return f"Worst day on the Beaches buses since {since}"
    if gap and gap["gap_min"] >= 45:
        return f"{gap['gap_min']} min wait for a {gap['route']} today"
    if worst and worst[1] >= 5:
        return f"{worst[0]}: {worst[1]} trips cancelled today" if "&" not in worst[0] else f"{worst[0]}: {worst[1]} trips cancelled each today"
    return f"{d['cxl']:,} Beaches bus trips cancelled today"


HOOK_TYPE = ""   # which kind of hook today's is (11 Dec 2026), logged so the same kind isn't used two days running
GOOD_HOOKS = {"quiet", "best", "good_streak"}
HOOK_LOG = os.path.join(OUT_DIR, "hook_log.json")
PEAK_AM, PEAK_PM = ("06:00", "09:00"), ("16:00", "19:00")


def _area_routes():
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import group_posts
        return [(g["area"], set(g["routes"])) for g in group_posts.GROUPS if g.get("routes") and g.get("hooks", True)]
    except Exception:
        return []


def hook_candidates(today, d, since, gap, worst, daily, routes, quiet=False):
    """Every hook the day's figures support, as (kind, score, text). Higher score = stronger. Built only from
    figures in the post or the site's own data (no new claims). 11 Dec 2026: 8 kinds, owner OK'd."""
    out = []
    iso = today.isoformat()
    by_day = {r["date"]: r for r in daily if r["date"] >= DATA_START.isoformat() and n(r["scheduled"])}
    rate = lambda r: n(r["cancelled"]) / n(r["scheduled"])
    lvl_of = lambda day: int(rating(period(daily, routes, {day}))[0])
    # records (always win; allowed two days running)
    if since == "start":
        out.append(("record", 100, "Worst day on the Beaches buses since tracking began"))
    elif since:
        try:   # "worst since 3 days ago" isn't much of a headline: only a must-use if it's a week or more back
            back = (today - dt.datetime.strptime(f"{since} {today.year}", "%a %d %b %Y").date()).days % 366
        except ValueError:
            back = 99
        out.append(("record" if back >= 7 else "since", 90 if back >= 7 else 58, f"Worst day on the Beaches buses since {since}"))
    # 1 the specific bus: a peak-hour trip on a busy route that was cancelled and already due
    if d["cxl"]:
        now = dt.datetime.now(SYD).strftime("%H:%M")
        busy = Counter({r["route"]: n(r["scheduled"]) for r in routes if r["date"] == iso})
        best = None
        try:   # planned (event / road closure) cancellations aren't counted
            planned_ids = {r["trip_id"] for r in rows("planned.csv") if r.get("op") == "KD" and r.get("service_date") == iso}
        except OSError:
            planned_ids = set()
        for c in rows("cancellations.csv"):
            if c.get("service_date") != iso or c.get("school") or c.get("reinstated") or c.get("trip_id") in planned_ids:
                continue
            st = (c.get("start_time") or "")[:5]
            if not st or st > now or not (PEAK_AM[0] <= st < PEAK_AM[1] or PEAK_PM[0] <= st < PEAK_PM[1]):
                continue
            k = (busy.get(c["route"], 0), st)
            if not best or k > best[0]:
                best = (k, c, st)
        if best and best[0][0] >= 20:
            c, st = best[1], best[2]
            dest = re.split(r" via | Wharf| Station", c["headsign"] or "")[0].strip() or c["headsign"]
            out.append(("bus", 70, f"The {fmt_time(st)} {c['route']} to {dest} was cancelled"))
    # 2 was yours one of them
    if d["cxl"] >= 20:
        out.append(("yours", 40, f"{d['cxl']:,} Beaches buses cancelled today. Was yours one?"))
    # 3 streaks
    days = sorted(by_day)
    if iso in by_day:
        k = 0
        for day in reversed(days):
            if n(by_day[day]["cancelled"]) >= 100: k += 1
            else: break
        if k >= 3:
            out.append(("bad_streak", 60 + k, f"{_ordinal(k)} day in a row over 100 buses cancelled"))
        k = 0
        for day in reversed(days):
            if lvl_of(day) == 0: k += 1
            else: break
        if k >= 3:
            out.append(("good_streak", 65 + k, f"{_ordinal(k)} good day in a row on the Beaches buses 🙌"))
    # 4 vs usual (like for like, so a Saturday isn't compared with a weekday)
    lfl = like_for_like(today, daily, routes)
    if lfl and iso in by_day:
        pool_rate = None
        try:
            if today.weekday() >= 5:
                pool = {(today - dt.timedelta(weeks=i)).isoformat() for i in range(1, 9)}
            else:
                pool = {(today - dt.timedelta(days=i)).isoformat() for i in range(1, 29) if (today - dt.timedelta(days=i)).weekday() < 5}
            p = period(daily, routes, pool)
            pool_rate = p["cxl"] / p["sched"] if p["sched"] else None
        except Exception:
            pass
        if pool_rate:
            x = rate(by_day[iso]) / pool_rate
            usual = "Saturday" if today.weekday() == 5 else "Sunday" if today.weekday() == 6 else "weekday"
            if x >= 1.8:
                out.append(("vs", 50 + min(20, int(x * 5)), f"{x:.0f}x more cancellations than a usual {usual}" if x >= 2.5
                            else f"Almost double the cancellations of a usual {usual}"))
            elif x <= 0.5 and n(by_day[iso]["cancelled"]):
                out.append(("vs", 55, f"Half the usual cancellations today 👏"))
    # 5 morning peak sting
    pk = d.get("peak") or {}
    if pk.get("am_scheduled", 0) >= 100 and pk.get("am_cancelled", 0) and pk["am_cancelled"] / pk["am_scheduled"] >= 0.05:
        out.append(("peak", 55, f"{one_in(pk['am_cancelled'], pk['am_scheduled']).capitalize()} morning peak buses cancelled"))
    # 6 back-to-back gaps / long wait
    if gap and gap.get("cancelled_in_row", 0) >= 2 and gap["gap_min"] >= 30:
        out.append(("gap", 65, f"{_words(gap['cancelled_in_row'])} {gap['route']}s in a row cancelled: {gap['gap_min']} min wait"))
    elif gap and gap["gap_min"] >= 45:
        out.append(("gap", 52, f"{gap['gap_min']} min wait for a {gap['route']} today"))
    # worst route (the old standby)
    if worst and worst[1] >= 5:
        out.append(("route", 45, f"{worst[0]}: {worst[1]} trips cancelled today" if "&" not in worst[0]
                    else f"{worst[0]}: {worst[1]} trips cancelled each today"))
    # 7 suburb hit hardest
    areas = []
    for area, rs in _area_routes():
        sc = sum(n(r["scheduled"]) for r in routes if r["date"] == iso and r["route"] in rs)
        cx = sum(n(r["cancelled"]) for r in routes if r["date"] == iso and r["route"] in rs)
        if sc >= 50 and cx >= 5:
            areas.append((cx / sc, area, cx, sc))
    if areas and d["sched"]:
        r_, area, cx, sc = max(areas)
        if r_ >= 1.3 * d["cxl"] / d["sched"] and r_ >= 0.025:   # clearly worse than the rest, and at least 1 in 40
            out.append(("area", 48, f"{area} copped it worst today: {one_in(cx, sc)} buses cancelled"))
    # 8 good news: best day in a while
    if iso in by_day and len(days) >= 7:
        lower = [day for day in days[:-1] if rate(by_day[day]) <= rate(by_day[iso])]
        if not lower:
            out.append(("best", 80, "Best day on the Beaches buses since tracking began 🙌"))
        else:
            last = max(lower)
            gap_days = (today - dt.date.fromisoformat(last)).days
            if gap_days >= 7:
                out.append(("best", 75, f"Best day on the Beaches buses since {dt.date.fromisoformat(last).strftime('%a %-d %b')} 🙌"))
    if quiet:
        out = [o for o in out if o[0] in GOOD_HOOKS | {"vs"} and not o[2].startswith(("Almost", "1x", "2x", "3x", "4x", "5x"))]
        out.append(("quiet", 30, "Quiet day on the Beaches buses"))
    else:
        out.append(("total", 20, f"{d['cxl']:,} Beaches bus trips cancelled today"))
    return out


def _ordinal(k):
    return f"{k}{'th' if 10 <= k % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(k % 10, 'th')}"


def _words(k):
    return {2: "Two", 3: "Three", 4: "Four", 5: "Five"}.get(k, str(k))


def pick_hook(today, d, since, gap, worst, daily, routes, quiet=False):
    """Random hook each day (12 Dec 2026, Trappy): a milestone (worst or best day since tracking began, or a
    week+) always leads; otherwise a random pick, never yesterday's kind and avoiding kinds used in the last
    4 days where possible. Seeded by the date so every run that day gets the same hook. Sets HOOK_TYPE."""
    global HOOK_TYPE
    try:
        log = load_json(HOOK_LOG)
    except (OSError, ValueError):
        log = {}
    yday = log.get((today - dt.timedelta(days=1)).isoformat(), "")
    recent = Counter(log.get((today - dt.timedelta(days=i)).isoformat(), "") for i in range(1, 5))
    cands = hook_candidates(today, d, since, gap, worst, daily, routes, quiet)
    big = sorted((c for c in cands if c[0] == "record" or c[1] >= 80), key=lambda c: -c[1])
    rng = random.Random(f"{today.isoformat()}-{quiet}")
    fresh = [c for c in cands if not recent[c[0]]] or [c for c in cands if c[0] != yday] or cands
    pick = big[0] if big else rng.choice(fresh)
    HOOK_TYPE = pick[0]
    return pick[2]


def log_hook(today, kind=None):
    """After the daily post goes up: remember today's hook kind (kept 30 days)."""
    kind = kind or HOOK_TYPE
    if not kind:
        return
    try:
        log = load_json(HOOK_LOG)
    except (OSError, ValueError):
        log = {}
    log[today.isoformat()] = kind
    cut = (today - dt.timedelta(days=30)).isoformat()
    log = {k: v for k, v in log.items() if k >= cut}
    with open(HOOK_LOG, "w") as fh:
        json.dump(log, fh, indent=1)


def reel_gap():
    """Longest wait today as short text for the daily Reel, e.g. '60 min · 180 to Collaroy Plateau'."""
    try:
        gaps = [g for g in (load_json(os.path.join(DATA, "live.json")).get("gaps") or []) if g.get("gap_min")]
    except (OSError, ValueError):
        return ""
    g = max(gaps, key=lambda g: g["gap_min"], default=None)
    return f"{g['gap_min']} min · {g['route']} to {g['headsign']}" if g and g["gap_min"] >= 30 else ""


def load_json(path):
    with open(path) as fh:
        return json.load(fh)


def post_facebook_text(text):
    """Plain text post on the Page (no image)."""
    text = caption_fit.fit(text)
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    r = requests.post(f"{FB_API}/{page}/feed", data={"message": text, "access_token": token}, timeout=60)
    if r.status_code >= 400:
        global LAST_ERROR
        LAST_ERROR = re.sub(r"access_token=[^&\s]+", "access_token=***", r.text[:300])
        print("Facebook error:", LAST_ERROR)
        return False
    print("Facebook: posted (text)")
    return True


def upload_hidden_photo(image_path):
    """Put the card on Facebook unpublished, only so Instagram (which needs an image) can copy it."""
    global LAST_PHOTO
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    try:
        with open(image_path, "rb") as fh:
            r = requests.post(f"{FB_API}/{page}/photos", data={"published": "false", "access_token": token},
                              files={"source": ("card.png", fh, "image/png")}, timeout=60)
        LAST_PHOTO = r.json().get("id") if r.status_code < 400 else None
    except (requests.RequestException, ValueError):
        LAST_PHOTO = None
    return bool(LAST_PHOTO)


def post_facebook(text, image_path):
    text = caption_fit.fit(text)
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    with open(image_path, "rb") as fh:
        r = requests.post(f"{FB_API}/{page}/photos", data={"caption": text, "access_token": token},
                          files={"source": ("card.png", fh, "image/png")}, timeout=60)
    if r.status_code >= 400:
        global LAST_ERROR
        LAST_ERROR = re.sub(r"access_token=[^&\s]+", "access_token=***", r.text[:300])
        print("Facebook error:", LAST_ERROR)
        return False
    global LAST_PHOTO
    LAST_PHOTO = r.json().get("id")
    print("Facebook: posted")
    return True


FB_NOTE = ""   # how the last daily went up on Facebook (reel / photo fallback), saved in posted.json


def post_facebook_reel(mp4, text, cover=None):
    """Daily Reel on the Facebook Page (standard daily release from 6 Dec 2026). Returns True if posted,
    False if it clearly didn't (caller then posts the photo instead), None if unsure (don't post again)."""
    global LAST_ERROR
    text = caption_fit.fit(text)
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    try:
        r = requests.post(f"{FB_API}/{page}/video_reels", data={"upload_phase": "start", "access_token": token}, timeout=60)
        vid = r.json().get("video_id") if r.status_code < 400 else None
        if not vid:
            LAST_ERROR = "FB reel start: " + re.sub(r"access_token=[^&\s]+", "access_token=***", r.text[:200])
            print(LAST_ERROR)
            return False
        size = os.path.getsize(mp4)
        with open(mp4, "rb") as fh:
            u = requests.post(f"https://rupload.facebook.com/video-upload/{FB_API.rsplit('/', 1)[-1]}/{vid}",
                              headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)},
                              data=fh.read(), timeout=180)
        if u.status_code >= 400:
            LAST_ERROR = "FB reel upload: " + u.text[:200]
            print(LAST_ERROR)
            return False
    except (requests.RequestException, ValueError, OSError) as exc:
        LAST_ERROR = f"FB reel: {type(exc).__name__}"
        print(LAST_ERROR)
        return False
    try:   # from here on the Reel may already be live, so never fall back to a second post
        r = requests.post(f"{FB_API}/{page}/video_reels", data={"upload_phase": "finish", "video_id": vid,
                          "video_state": "PUBLISHED", "description": text, "access_token": token}, timeout=120)
        if r.status_code >= 400 or not r.json().get("success"):
            LAST_ERROR = "FB reel finish: " + r.text[:200]
            print(LAST_ERROR)
            return False
    except (requests.RequestException, ValueError) as exc:
        LAST_ERROR = f"FB reel finish unsure: {type(exc).__name__}"
        print(LAST_ERROR)
        return None
    try:   # 11 Dec 2026: make sure the text description actually landed on the Reel; set it again if it's empty
        import time
        time.sleep(5)
        g = requests.get(f"{FB_API}/{vid}", params={"fields": "description", "access_token": token}, timeout=30)
        if g.status_code < 400 and not (g.json().get("description") or "").strip():
            fx = requests.post(f"{FB_API}/{vid}", data={"description": text, "access_token": token}, timeout=60)
            print("Facebook: Reel text was missing,", "added" if fx.status_code < 400 else "not added: " + fx.text[:150])
        else:
            print("Facebook: Reel text", "checked" if g.status_code < 400 else "not checked: " + g.text[:150])
    except (requests.RequestException, ValueError) as exc:
        print("Facebook: Reel text not checked:", type(exc).__name__)
    if cover and os.path.exists(cover):   # cover = finished card, not the opening "0" frame
        try:
            with open(cover, "rb") as fh:
                t = requests.post(f"{FB_API}/{vid}/thumbnails", data={"is_preferred": "true", "access_token": token},
                                  files={"source": ("cover.png", fh, "image/png")}, timeout=60)
            print("Facebook: Reel cover", "set" if t.status_code < 400 else "not set: " + t.text[:150])
        except requests.RequestException as exc:
            print("Facebook: Reel cover not set:", type(exc).__name__)
    print("Facebook: Reel posted")
    return True


def configured():
    return bool((os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID) and os.environ.get("FB_PAGE_TOKEN", "").strip())


# 27 Dec 2026: a reason to follow that helps people (owner's call): the free alerts, in place of "follow for tomorrow's numbers"
FOLLOW = "🔔 Free alerts when your bus is cancelled: https://nbbuswatch.github.io/#alerts"
FOLLOW_WEEKLY = FOLLOW


def explain(err):
    """Turn a Facebook error into a plain reason, so the alert says what to fix."""
    m = re.search(r"\{.*\}", err or "", re.S)
    if m:
        try:
            return diagnose(400, m.group(0))[1]
        except Exception:
            pass
    return err


# Hashtags added to the end of every Facebook post. Neutral: no operator-blaming or political tags.
# 27 Dec 2026: 3 to 5 local tags on every post; the first 3 always stay when a caption is trimmed to 400.
HASHTAGS = {
    "summary": "#NorthernBeaches #Manly #DeeWhy #NorthernBeachesBusWatch #SydneyBuses",
    "bad":     "#NorthernBeaches #Manly #DeeWhy #BusCancellations #NorthernBeachesBusWatch",
    "weekly":  "#NorthernBeaches #Manly #DeeWhy #NorthernBeachesBusWatch #SydneyCommute",
    "saturday": "#NorthernBeaches #Manly #DeeWhy #NorthernBeachesBusWatch",
}


def with_hashtags(text, kind, score, ref=""):
    if kind != "weekly" and score >= 3:   # Bad or Extremely bad on the dial
        kind = "bad"
    ref_line = f"\n🧾 Ref {ref}" if ref else ""
    mood = set(BAD_LINES + VERY_BAD_LINES + LATE_LINES + WEEK_BAD_LINES + WEEK_VERY_BAD_LINES + WEEK_LATE_LINES)
    return caption_fit.fit(f"{text}{ref_line}\n\n{HASHTAGS.get(kind, HASHTAGS['summary'])}", mood=mood)


def ig_caption(text):
    """Instagram doesn't make links clickable in captions: point to the link in bio instead."""
    out = []
    for line in (text or "").splitlines():
        if "http" in line:
            if line.startswith("👉"):
                out.append("👉 Link in bio")
            elif line.startswith("🔔"):
                out.append(line[:line.index("http")].rstrip(" :") + ": link in bio")
            continue
        out.append(line)
    return caption_fit.fit("\n".join(out).strip())


def post_instagram(kind, caption=""):
    """Cross-post the image just put on Facebook to the linked Instagram business account.
    Uses Facebook's copy of the image (a public JPEG), so nothing else needs hosting.
    Never affects the Facebook result; the outcome goes in IG_RESULT."""
    global IG_RESULT
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not LAST_PHOTO:
        IG_RESULT = "skipped: no Facebook photo to copy"
        return False
    try:
        r = requests.get(f"{FB_API}/{page}", params={"fields": "instagram_business_account", "access_token": token}, timeout=30)
        ig = (r.json().get("instagram_business_account") or {}).get("id") if r.status_code < 400 else None
        if not ig:
            IG_RESULT = ("not linked: no Instagram business account on the Page yet" if r.status_code < 400
                         else "can't see Instagram: " + diagnose(r.status_code, r.text)[1])
            print("Instagram:", IG_RESULT)
            return False
        imgs = requests.get(f"{FB_API}/{LAST_PHOTO}", params={"fields": "images", "access_token": token}, timeout=30).json().get("images") or []
        if not imgs:
            IG_RESULT = "skipped: couldn't get the image back from Facebook"
            return False
        url = max(imgs, key=lambda i: i.get("width", 0))["source"]
        data = {"image_url": url, "access_token": token}
        if kind == "story":
            data["media_type"] = "STORIES"
        else:
            data["caption"] = ig_caption(caption)
        r = requests.post(f"{FB_API}/{ig}/media", data=data, timeout=60)
        if r.status_code >= 400:
            IG_RESULT = "failed: " + diagnose(r.status_code, r.text)[1]
            print("Instagram:", IG_RESULT)
            return False
        cid = r.json().get("id")
        import time
        for _ in range(12):   # wait for Instagram to fetch the image (usually a few seconds)
            st = requests.get(f"{FB_API}/{cid}", params={"fields": "status_code", "access_token": token}, timeout=30).json().get("status_code")
            if st == "FINISHED":
                break
            if st in ("ERROR", "EXPIRED"):
                IG_RESULT = f"failed: Instagram couldn't process the image ({st})"
                return False
            time.sleep(5)
        r = requests.post(f"{FB_API}/{ig}/media_publish", data={"creation_id": cid, "access_token": token}, timeout=60)
        if r.status_code >= 400:
            IG_RESULT = "failed: " + diagnose(r.status_code, r.text)[1]
            print("Instagram:", IG_RESULT)
            return False
        IG_RESULT = "ok"
        print("Instagram: posted", kind)
        return True
    except (requests.RequestException, ValueError, KeyError) as exc:
        IG_RESULT = f"failed: {type(exc).__name__}"
        return False


IG_LICENSED_MUSIC = False   # 11 Dec 2026: our own tracks always; Instagram track only if ours fails


def has_sound(mp4):
    """True if the video has an audio track that isn't silent (our own music made it in)."""
    import subprocess
    try:
        r = subprocess.run([card_styles._ffmpeg() or "ffmpeg", "-hide_banner", "-i", mp4, "-map", "0:a:0",
                            "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=60)
        m = re.search(r"mean_volume: (-?[0-9.]+) dB", r.stderr)
        return bool(m) and float(m.group(1)) > -50
    except Exception:
        return True   # can't check: assume ours is fine
REEL_MOODS = ["upbeat", "feel good", "summer", "chill", "sunny", "happy"]   # music search, rotates weekly


def pick_music(ig, token, week):
    """An Instagram-licensed track for the Reel (Audio API). Tries this week's mood, then other moods, then
    trending (no search). Returns (audio_id, title) or (None, reason incl. a snippet of what came back)."""
    moods = REEL_MOODS[week % len(REEL_MOODS):] + REEL_MOODS[:week % len(REEL_MOODS)] + [None]
    last = ""
    for mood in moods:
        params = {"audio_type": "music", "user_id": ig, "access_token": token}
        if mood:
            params["search_query"] = mood
        try:
            r = requests.get(f"{FB_API}/ig_audio", params=params, timeout=30)
        except requests.RequestException as exc:
            last = f"music search failed: {type(exc).__name__}"
            continue
        if r.status_code >= 400:
            return None, "music search refused: " + diagnose(r.status_code, r.text)[1][:150]
        try:
            body = r.json()
        except ValueError:
            body = {}
        items = body.get("data") or body.get("audio") or body.get("results") or []
        if isinstance(items, dict):
            items = items.get("data") or list(items.values())
        for it in items if isinstance(items, list) else []:
            aid = it.get("id") or it.get("audio_id") or it.get("audio_asset_id") if isinstance(it, dict) else None
            if aid:
                return str(aid), (it.get("title") or it.get("name") or mood or "trending")[:60]
        last = f"no music found (last reply: {re.sub(r'access_token=[^&\\s]+', '', r.text)[:160]})"
    return None, last


def post_instagram_reel(W, caption, make=None, label="weekly", thumb_ms=None):
    """Instagram Reel (daily or weekly): animated card with music. Uploads the video straight to
    Instagram (resumable upload), so nothing needs hosting. Returns True if published."""
    global IG_RESULT
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    try:
        r = requests.get(f"{FB_API}/{page}", params={"fields": "instagram_business_account", "access_token": token}, timeout=30)
        ig = (r.json().get("instagram_business_account") or {}).get("id") if r.status_code < 400 else None
        if not ig:
            IG_RESULT = "reel skipped: Instagram not linked"
            return False
        mp4 = (make or (lambda out: card_styles.weekly_reel(W, out)))(os.path.join(OUT_DIR, f"{label}_reel.mp4"))
        if not mp4:
            IG_RESULT = "reel skipped: video couldn't be made"
            return False
        # 11 Dec 2026: music back on. The video already carries one of our own tracks (random each day); if
        # Instagram offers a licensed track, use that instead, from a random mood
        import random as _r
        # 11 Dec 2026 (owner's call): our own tracks (funk mix) every time on Instagram too, no licensed IG track.
        # Set IG_LICENSED_MUSIC = True to go back to trying an Instagram track first.
        # Backup only: if our track failed (video silent or no audio), try a licensed Instagram track instead.
        ours_ok = has_sound(mp4)
        audio_id, music = (pick_music(ig, token, _r.randrange(len(REEL_MOODS)))
                           if IG_LICENSED_MUSIC or not ours_ok else (None, ""))
        if not ours_ok:
            print("Instagram: our track missing/silent, trying an Instagram track:", music or "none found")
        if not audio_id:
            music = f"own track {card_styles.LAST_TRACK or ''}".strip()
        data = {"media_type": "REELS", "upload_type": "resumable", "caption": ig_caption(caption),
                "share_to_feed": "true", "access_token": token,
                # cover = the finished card near the end, not the opening frame (which shows a "0" count)
                "thumb_offset": str(thumb_ms) if thumb_ms is not None else
                "9000" if label == "daily" else "29000" if label == "timelapse" else "11000"}
        if audio_id:
            data["audio_configuration"] = json.dumps({"audio_id": audio_id, "audio_volume": 80, "video_volume": 0})
        r = requests.post(f"{FB_API}/{ig}/media", data=data, timeout=60)
        if r.status_code >= 400 and audio_id:   # music refused: still post the Reel, silent
            data.pop("audio_configuration", None)
            music = "own track (IG track refused: " + diagnose(r.status_code, r.text)[1][:80] + ")"
            r = requests.post(f"{FB_API}/{ig}/media", data=data, timeout=60)
        if r.status_code >= 400:
            IG_RESULT = "reel failed: " + diagnose(r.status_code, r.text)[1]
            return False
        cid = r.json().get("id")
        size = os.path.getsize(mp4)
        with open(mp4, "rb") as fh:
            u = requests.post(f"https://rupload.facebook.com/ig-api-upload/{FB_API.rsplit('/', 1)[-1]}/{cid}",
                              headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)},
                              data=fh.read(), timeout=180)
        if u.status_code >= 400:
            IG_RESULT = "reel upload failed: " + diagnose(u.status_code, u.text)[1]
            return False
        import time
        for _ in range(36):   # video processing usually takes 10-60 s
            st = requests.get(f"{FB_API}/{cid}", params={"fields": "status_code,status", "access_token": token}, timeout=30).json()
            if st.get("status_code") == "FINISHED":
                break
            if st.get("status_code") in ("ERROR", "EXPIRED"):
                IG_RESULT = f"reel failed: Instagram couldn't process the video ({st.get('status', '')[:120]})"
                return False
            time.sleep(5)
        r = requests.post(f"{FB_API}/{ig}/media_publish", data={"creation_id": cid, "access_token": token}, timeout=60)
        if r.status_code >= 400:
            IG_RESULT = "reel failed: " + diagnose(r.status_code, r.text)[1]
            return False
        IG_RESULT = f"ok (reel, music: {music})"
        print(f"Instagram: {label} Reel posted", IG_RESULT)
        return True
    except (requests.RequestException, ValueError, KeyError, OSError) as exc:
        IG_RESULT = f"reel failed: {type(exc).__name__}"
        return False


COPIES = os.path.join(OUT_DIR, "copies")
COPIES_KEEP_DAYS = 30     # images and post text
RECEIPTS_KEEP_DAYS = 400  # the receipt record (ref, figures, data snapshot) stays longer, for queries
REF_LETTER = {"summary": "D", "story": "S", "weekly": "W", "timelapse": "T", "showdown": "A", "route": "R", "cdc": "C"}


def _copies_log():
    try:
        return load_json(os.path.join(COPIES, "log.json"))
    except (OSError, ValueError):
        return []


def new_ref(kind, now=None):
    """Receipt number for a post: BW-<ddmmyy>-<D daily | S story | W weekly>, then -2, -3 if that type
    already went out today. Stamped on the image and the end of the text, and saved with the figures."""
    now = now or dt.datetime.now(SYD)
    base = f"BW-{now.strftime('%d%m%y')}-{REF_LETTER.get(kind, 'X')}"
    used = {e.get("ref") for e in _copies_log()}
    ref, k = base, 1
    while ref in used:
        k += 1
        ref = f"{base}-{k}"
    return ref


def data_snapshot(day):
    """What the figures were worked out from, kept with the receipt: the day's r8_daily.csv row and
    when the data was last collected. The 'update data' commit just after posted_at holds the full files."""
    snap = {}
    try:
        snap["data_updated"] = load_json(os.path.join(DATA, "summary.json")).get("updated")
    except (OSError, ValueError):
        pass
    try:
        snap["daily_row"] = next((r for r in rows("history/r8_daily.csv") if r["date"] == day), None)
    except OSError:
        pass
    return snap


def save_copy(kind, fb_text, fb_has_image, ig_caption_text, image_path, ref="", figures=None, day=None):
    """Keep an exact copy of what just went up (text + image) in data/social/copies/, so it can be pasted into
    Facebook groups. log.json is newest first; entries and images older than COPIES_KEEP_DAYS are removed.
    Never stops a post: any problem is only printed."""
    try:
        import shutil
        now = dt.datetime.now(SYD)
        os.makedirs(COPIES, exist_ok=True)
        cid = ref or f"{now.strftime('%Y-%m-%d-%H%M')}-{kind}"
        image = f"{cid}.png"
        shutil.copyfile(image_path, os.path.join(COPIES, image))
        log_path = os.path.join(COPIES, "log.json")
        log = _copies_log()
        entry = {"id": cid, "ref": ref, "kind": kind, "posted_at": now.isoformat(timespec="minutes"),
                 "facebook_text": fb_text or "", "facebook_has_image": bool(fb_has_image),
                 "instagram_caption": ig_caption(ig_caption_text) if ig_caption_text else "",
                 "instagram": IG_RESULT, "image": image,
                 "figures": json.loads(json.dumps(figures or {}, default=str)),
                 **data_snapshot(day or now.date().isoformat())}
        log = [entry] + [e for e in log if e.get("id") != cid]
        img_cut = (now - dt.timedelta(days=COPIES_KEEP_DAYS)).isoformat()
        rec_cut = (now - dt.timedelta(days=RECEIPTS_KEEP_DAYS)).isoformat()
        keep = []
        for e in log:
            # 25 Dec 2026: some hand-made card entries have posted_at null, which broke every auto copy since 12 Dec
            # (None < str). Entries with no date are kept as they are.
            pa = e.get("posted_at") or ""
            if pa and pa < rec_cut:
                continue
            if pa and pa < img_cut and e.get("image"):   # older than 30 days: keep the receipt, drop image + text
                e = {**e, "image": "", "facebook_text": "", "instagram_caption": ""}
            keep.append(e)
        wanted = {e.get("image") for e in keep}
        for fn in os.listdir(COPIES):
            if fn.endswith(".png") and fn not in wanted:
                os.remove(os.path.join(COPIES, fn))
        with open(log_path, "w") as fh:
            json.dump(keep, fh, indent=1, ensure_ascii=False)
        print("Copy saved:", cid)
    except Exception as exc:   # a copy must never break posting
        print("Copy not saved:", type(exc).__name__, str(exc)[:150])


def build(kind):
    """Make everything a post needs (figures, text, image, Reel) without posting. Returns a dict for send()."""
    os.makedirs(OUT_DIR, exist_ok=True)
    img = os.path.join(OUT_DIR, f"{kind}.png")
    ref = new_ref(kind)
    print("Receipt:", ref)
    if kind == "story":   # morning story: short video (image fallback), no caption
        story_mp4 = None
        SD = morning_figures()
        story_day = dt.datetime.now(SYD).date().isoformat()
        if SD:
            SD["ref"] = ref
            SD["weather"] = weather.now()
            try:   # 11 Dec 2026: the 7am story is a short video with music (still image if the video fails)
                story_mp4 = card_styles.draw_morning_story(SD, img, os.path.join(OUT_DIR, "story.mp4"))
            except Exception as exc:
                print("Story video not made:", exc)
                story_mp4 = None
            if not (story_mp4 and os.path.exists(img)):
                story_mp4 = None
                card_styles.draw_morning_story(SD, img)
        else:   # live data stale: fall back to yesterday's full result rather than show old "right now" figures
            print("Live data not current; story shows yesterday instead")
            SD = story_figures()
            SD["ref"] = ref
            card_styles.draw_story(SD, img)
            story_day = (dt.datetime.now(SYD).date() - dt.timedelta(days=1)).isoformat()
        print("Story image:", img)
        return {"kind": kind, "img": img, "ref": ref, "figs": SD, "story_day": story_day, "video": story_mp4}
    W = D = None
    if kind == "weekly":   # Monday morning week in review
        f = weekly_figures()
        W = draw_weekly_new(f, img, ref)
        ig_text = f["text"]
    elif REEL_V2:   # 27 Dec 2026: simple 10 s Reel, see tools/reel_v2.py
        import reel_v2
        now = dt.datetime.now(SYD)
        morning = now.hour < MORNING_UNTIL and summary_slot(now.date()) == "am"
        global HOOK_TYPE
        P = reel_v2.build(sys.modules[__name__], ref, img, morning and not WORST_POST, kind,
                          useful=REEL_DAYS.get(now.weekday()) == "useful" and not WORST_POST)
        HOOK_TYPE = P["hook_type"]
        P["worst"] = bool(WORST_POST)
        return P
    else:
        f = figures()
        ig_text = f["text"]   # Instagram keeps the full figures as the caption under the card
        f["text"], _big_day = daily_text()   # image goes on every day now, not just bad ones
        if HOOK:   # same hook leads the Instagram caption
            ig_text = f"{'✅' if HOOK_TYPE in GOOD_HOOKS else '🚨'} {HOOK}\n\n{ig_text}"
        if QUESTION:   # and the same comment question, just above the link and follow lines
            ls = ig_text.split("\n")
            at = next((i for i, ln in enumerate(ls) if ln.startswith(("ℹ️", "👉", "📲", "👍"))), len(ls))
            ig_text = "\n".join(ls[:at] + [QUESTION, ""] + ls[at:])
        D = card_data()
        D["ref"] = ref
        D["hook"] = HOOK
        D["weather"] = WEATHER
        print("Image style:", card_styles.draw_daily(D, img, dt.datetime.now(SYD).date()))
        D["gap"] = reel_gap()
    text = with_hashtags(f["text"], kind, f.get("score", 0), ref)
    ig_text = with_hashtags(ig_text, kind, f.get("score", 0), ref)
    reel_mp4 = None
    reel_cover = os.path.join(OUT_DIR, f"{kind}_reel_cover.png")
    try:
        if kind == "summary":   # standard release (6 Dec 2026): the same Reel on Facebook and Instagram
            reel_mp4 = card_styles.daily_reel(D, os.path.join(OUT_DIR, "daily_reel.mp4"), still=reel_cover)
        elif kind == "weekly" and W and not WEEKLY_AS_IMAGE:   # Monday: same standard Reel, teal ticket
            reel_mp4 = card_styles.weekly_reel(W, os.path.join(OUT_DIR, "weekly_reel.mp4"), still=reel_cover)
    except Exception as exc:
        print("Reel not made:", exc)
    if os.path.exists(reel_cover):
        # one look everywhere: the post image (photo fallback, Instagram fallback, group copy) is the
        # Reel's finished frame, not the older ticket card
        import shutil
        shutil.copyfile(reel_cover, img)
    else:
        reel_cover = None
    return {"kind": kind, "img": img, "ref": ref, "text": text, "ig_text": ig_text, "reel": reel_mp4, "hook_type": HOOK_TYPE,
            "cover": reel_cover, "figs": W if kind == "weekly" else D}


# 29 Dec 2026 (owner's call: "Same with insta. Dont post the daily stats. Just do the weekly round up & featured
# vids", then "Take both off" for the Saturday video and Thursday tip Reel): the 6:45am story, every daily Reel
# (numbers, Thursday tip, bad-day extras) and the Saturday 10am post go to Facebook only. Instagram gets just the
# Monday weekly roundup from here, plus the hand-made feature Reels posted by hand.
# True = that post back on Instagram.
IG_DAILY_STATS = False   # 6:45am story + daily numbers Reel
IG_SATURDAY = False      # Saturday 10am rotation / time-lapse
# Thursday handy-tip Reel: paused while the weekly feature Reel series runs (last one Thu 25 Feb 2027), back by
# itself from this date (owner: "Re schedul that video to a later date", 29 Dec 2026).
IG_TIP_FROM = dt.date(2027, 3, 4)
IG_OFF_NOTE = "skipped: Facebook only (owner's call 29 Dec 2026)"
# 30 Dec 2026 (owner, after seeing the 6:45am morning update on the Page: "Stop it on FB too"): the Facebook Page
# matches Instagram. No 6:45am story, no daily numbers Reels or bad-day posts, no Saturday stats post. The Monday
# weekly roundup still posts; the Thursday tip Reel comes back from IG_TIP_FROM on both. Hand-made feature Reels
# are posted by hand and aren't touched here. True = that post back on (Facebook, and Instagram as set above).
FB_DAILY_STATS = False   # 6:45am story + daily numbers Reel + bad-day extras
FB_SATURDAY = False      # Saturday 10am rotation / time-lapse
# 30 Dec 2026 (owner: "Only post an updated fb&insta post if network hits the worst levels"): one exception. When
# today's network rating reaches Extremely bad (the dial's worst band: 10%+ trips cancelled, under 75% on time,
# or a morning/evening peak that bad), the day's numbers Reel goes to the Page and Instagram in the 5:30pm slot
# (Sunday 6pm). At most one such post in any WORST_GAP_DAYS days.
WORST_ALERT = True
WORST_SCORE = 4          # rating position 4+ = "Extremely bad"
WORST_GAP_DAYS = 7
WORST_POST = False       # set by auto() while it makes the worst-day post
# Note for later: the 30 Dec 2026 morning story had its hook banner and headline drawn over each other near the
# top of the card (card_styles.draw_morning_story). Fix that before turning the story back on.


def ig_wanted(P):
    """Whether this post also goes to Instagram."""
    if P.get("worst"):
        return True
    if P.get("kind") == "summary" and (P.get("figs") or {}).get("look") == "useful":
        return IG_DAILY_STATS or dt.datetime.now(SYD).date() >= IG_TIP_FROM
    if P.get("kind") in ("story", "summary"):
        return IG_DAILY_STATS
    return True


def posting_on(kind, day):
    """Whether an automatic post of this kind goes out at all on `day` (Facebook Page, then Instagram if wanted).
    Used by auto() and by the 9am email's post check."""
    if kind == "story":
        return FB_DAILY_STATS
    if kind == "summary":
        if REEL_V2 and REEL_DAYS.get(day.weekday()) == "useful":
            return FB_DAILY_STATS or day >= IG_TIP_FROM
        return FB_DAILY_STATS
    if kind in ("timelapse",) + SAT_ROTATION:
        return FB_SATURDAY
    return True


def send(P):
    """Post what build() made, to Facebook then Instagram. True if Facebook took it."""
    global LAST_ERROR, IG_RESULT, LAST_PHOTO, FB_NOTE
    IG_RESULT, LAST_PHOTO = "", None
    kind, img, ref = P["kind"], P["img"], P["ref"]
    if kind == "story":
        try:
            vid = P.get("video") if P.get("video") and os.path.exists(P["video"]) else None
            ok = post_story_video(vid) if vid else False
            if ok and not ig_wanted(P):
                IG_RESULT = IG_OFF_NOTE
            elif ok:
                if not post_instagram_story_video(vid):   # Instagram video refused: the still instead
                    note = IG_RESULT
                    if upload_hidden_photo(img):
                        post_instagram("story")
                    IG_RESULT = f"{IG_RESULT} (still; video failed: {note[:80]})"
            else:
                if vid:
                    print("Video story didn't go, posting the still:", LAST_ERROR)
                ok = post_story(img)
                if ok and not ig_wanted(P):
                    IG_RESULT = IG_OFF_NOTE
                elif ok:
                    post_instagram("story")
            if ok:
                save_copy("story", "", True, "", img, ref, P["figs"], P["story_day"])
            return ok
        except Exception as exc:
            LAST_ERROR = f"{type(exc).__name__}: {str(exc)[:200]}"
            print("Facebook story failed:", LAST_ERROR)
            return False
    with_card = True   # Facebook: every daily and weekly post goes up with its image (owner's call, 5 Dec 2026)
    reel_mp4 = P.get("reel") if P.get("reel") and os.path.exists(P["reel"]) else None
    figs = P["figs"]
    try:
        ok = post_facebook_reel(reel_mp4, P["text"], P.get("cover")) if reel_mp4 else False
        fb_reel = ok is True
        FB_NOTE = "" if not reel_mp4 and kind not in ("summary", "weekly") else ("reel" if ok is True else "reel (finish unsure)" if ok is None
                   else f"photo (reel failed: {(LAST_ERROR or 'video not made')[:120]})")
        if ok is None:   # Facebook may have taken the Reel: don't risk a double post
            ok = True
        elif not ok:     # Reel didn't go: the photo post as before
            ok = post_facebook(P["text"], img) if with_card else post_facebook_text(P["text"])
        if ok and not ig_wanted(P):   # 29 Dec 2026: daily stats stay off Instagram
            IG_RESULT = IG_OFF_NOTE
        elif ok:
            remake = (lambda out: reel_mp4 or card_styles.weekly_reel(figs, out)) if kind == "weekly" else \
                     (lambda out: reel_mp4 or card_styles.daily_reel(figs, out))
            reel_ok = post_instagram_reel(figs if kind == "weekly" else None, P["ig_text"], remake,
                                          "weekly" if kind == "weekly" else "daily") \
                if kind == "summary" or (kind == "weekly" and not WEEKLY_AS_IMAGE) else False
            if not reel_ok:
                note = IG_RESULT
                if not LAST_PHOTO:
                    upload_hidden_photo(img)
                post_instagram(kind, P["ig_text"])   # daily post, or the Reel didn't work: plain photo instead
                if note:
                    IG_RESULT = f"{IG_RESULT} (after {note})"
        if ok:
            figs["facebook_format"] = "reel" if fb_reel else "photo"
            save_copy(kind, P["text"], with_card, P["ig_text"], img, ref, figs)
            if kind == "summary":
                try:
                    log_hook(dt.datetime.now(SYD).date(), P.get("hook_type"))
                except Exception as exc:
                    print("Hook not logged:", exc)
                try:
                    log_time_test(P)
                except Exception as exc:
                    print("Time test not logged:", exc)
        return ok
    except Exception as exc:
        LAST_ERROR = f"{type(exc).__name__}: {str(exc)[:200]}"
        print("Facebook failed:", LAST_ERROR)
        return False


def publish(kind="summary", dry=False):
    P = build(kind)
    print(P.get("text", ""), "\n--- with card")
    return True if dry else send(P)


# ---- Approval (11 Dec 2026, owner's request 6 Dec): every auto post waits for his OK by email ----------------
# When a post is due it is made as usual, then frozen in data/social/pending/ and emailed to the Bus Watch inbox
# as a preview. Reply YES (ok / y / 👍) to post it, NO (skip) to drop it. No answer within APPROVE_WAIT_H hours =
# not posted. Turn it off by putting "off" in data/social/approval.txt (missing file = on).
APPROVAL_FILE = os.path.join(OUT_DIR, "approval.txt")
PENDING_DIR = os.path.join(OUT_DIR, "pending")
APPROVE_WAIT_H = 2
YES_WORDS = {"yes", "y", "ok", "okay", "yep", "yeah", "yup", "post", "go", "approve", "approved", "sure", "👍", "✅"}
NO_WORDS = {"no", "n", "nah", "nope", "skip", "stop", "dont", "don't", "cancel", "❌", "👎"}


def approval_on():
    try:
        with open(APPROVAL_FILE) as fh:
            return fh.read().strip().lower() != "off"
    except OSError:
        return True


def save_pending(P):
    """Freeze a built post (files + text) so the approved post is exactly the preview."""
    import shutil
    os.makedirs(PENDING_DIR, exist_ok=True)
    k = P["kind"]
    Q = dict(P)
    for key, ext in (("img", "png"), ("reel", "mp4"), ("cover", "cover.png"), ("video", "video.mp4")):
        if P.get(key) and os.path.exists(P[key]):
            dst = os.path.join(PENDING_DIR, f"{k}.{ext}")
            shutil.copyfile(P[key], dst)
            Q[key] = dst
        else:
            Q[key] = None
    with open(os.path.join(PENDING_DIR, f"{k}.json"), "w") as fh:
        json.dump(Q, fh, indent=1, default=str, ensure_ascii=False)
    return Q


def load_pending(kind):
    with open(os.path.join(PENDING_DIR, f"{kind}.json")) as fh:
        Q = json.load(fh)
    for key in ("img", "reel", "cover", "video"):   # files live in pending/, wherever the repo is checked out
        if Q.get(key):
            Q[key] = os.path.join(PENDING_DIR, os.path.basename(Q[key]))
    return Q


KIND_NAME = {"summary": "daily Reel", "weekly": "Monday weekly Reel", "story": "6:45am story"}


def ask_approval(P, aid, deadline):
    """Email the preview to the Bus Watch inbox. True if sent."""
    import smtplib
    from email.message import EmailMessage
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        print("Approval: no GMAIL_USER / GMAIL_APP_PASSWORD, can't ask")
        return False
    m = EmailMessage()
    m["Subject"] = f"OK to post? {KIND_NAME.get(P['kind'], P['kind'])} [BW-OK {aid}]"
    m["From"] = f"Bus Watch <{user}>"
    m["To"] = user
    m["X-BusWatch"] = "approval-request"
    body = [f"Reply YES to post this now, or NO to skip it.",
            f"No reply by {deadline.strftime('%-I:%M%p').lower()} = it doesn't go up.", "",
            f"Ref: {P['ref']}", ""]
    if P.get("text"):
        body += ["--- Facebook text ---", P["text"], ""]
    if P.get("ig_text") and P.get("ig_text") != P.get("text"):
        body += ["--- Instagram caption ---", P["ig_text"], ""]
    m.set_content("\n".join(body))
    for key, sub in (("img", "png"), ("reel", "mp4")):
        f = P.get(key)
        if f and os.path.exists(f) and os.path.getsize(f) < 20_000_000:
            with open(f, "rb") as fh:
                m.add_attachment(fh.read(), maintype="video" if sub == "mp4" else "image", subtype=sub,
                                 filename=f"{P['ref']}.{sub}")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as s:
        s.login(user, pw)
        s.send_message(m)
    print("Approval asked:", aid)
    return True


def _first_line(msg):
    part = None
    if msg.is_multipart():
        for p_ in msg.walk():
            if p_.get_content_type() == "text/plain" and not p_.get_filename():
                part = p_
                break
    elif msg.get_content_type() == "text/plain":
        part = msg
    if part is None:
        return ""
    txt = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
    for line in txt.splitlines():
        line = line.strip()
        if line and not line.startswith(">"):
            return line
    return ""


def approval_answer(aid):
    """'yes', 'no' or '' from replies to the approval email (newest reply wins)."""
    import imaplib, email
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        return ""
    ans = ""
    with imaplib.IMAP4_SSL("imap.gmail.com", timeout=30) as im:
        im.login(user, pw)
        im.select('"[Gmail]/All Mail"', readonly=True)
        _, ids = im.search(None, "SUBJECT", f'"BW-OK {aid}"')
        for num in ids[0].split():
            _, data = im.fetch(num, "(RFC822)")
            msg = email.message_from_bytes(data[0][1])
            if msg.get("X-BusWatch") == "approval-request":
                continue
            words = re.findall(r"[\w']+|👍|👎|✅|❌", _first_line(msg).lower())
            if words and (words[0] in YES_WORDS):
                ans = "yes"
            elif words and (words[0] in NO_WORDS):
                ans = "no"
    return ans


TOKEN_CHECK_MIN = 30   # minutes between read-only token checks


def diagnose(status, body):
    """Plain-English reason for a failed Facebook call. Returns (state, reason).
    state: dead = replace the token, perms = token lacks a permission, wrong = not this Page's token,
    limited = rate limited (wait), blocked = Page/app restricted by Meta, down = Facebook problem."""
    try:
        e = json.loads(body).get("error", {})
    except (ValueError, AttributeError):
        e = {}
    code, sub, msg = e.get("code"), e.get("error_subcode"), (e.get("message") or body or "")[:200]
    if code == 190:
        why = {458: "app removed from your account", 459: "account checkpoint, log in to Facebook",
               460: "password changed", 463: "token expired", 464: "account unconfirmed",
               467: "token invalidated"}.get(sub, "token expired or revoked")
        return "dead", f"TOKEN DEAD ({why}): make a new Page token and replace the FB_PAGE_TOKEN secret. {msg}"
    if code in (102, 2500) or "access token" in msg.lower() and "invalid" in msg.lower():
        return "dead", f"TOKEN DEAD (invalid token): replace the FB_PAGE_TOKEN secret. {msg}"
    if code == 200 and "on behalf of user" in msg:
        return "dead", f"TOKEN DEAD (app access removed or lapsed for your account): make a new Page token. {msg}"
    if code in (10, 200, 3) or (code and 200 <= code <= 299):
        return "perms", f"MISSING PERMISSION: regenerate the token with pages_manage_posts, pages_read_engagement, pages_show_list. {msg}"
    if code in (4, 17, 32, 613, 80001):
        return "limited", f"RATE LIMITED by Facebook: no action needed, it retries. {msg}"
    if code == 368:
        return "blocked", f"BLOCKED: Facebook has restricted the Page or posting; check Page Quality in Meta Business Suite. {msg}"
    if code in (1, 2) or status >= 500:
        return "down", f"FACEBOOK ERROR (temporary, their end): it retries. {msg}"
    return "dead" if status in (400, 401, 403) else "down", f"UNKNOWN ERROR {status}: {msg}"


def token_check(fb, now):
    """Read-only check that the Page token still works (never posts). Runs at most every TOKEN_CHECK_MIN.
    Writes fb['token'] = {state, checked, since, reason, expires} into posted.json.
    When the token goes from broken to working, today's failed post tries are cleared so they retry."""
    tk = fb.setdefault("token", {})
    try:
        if "instagram" in tk and tk.get("checked") and (now - dt.datetime.fromisoformat(tk["checked"])).total_seconds() < TOKEN_CHECK_MIN * 60:
            return False
    except (ValueError, TypeError):
        pass
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    expires = None
    if not token:
        state, reason = "missing", "NO TOKEN: the FB_PAGE_TOKEN secret is empty or not passed to the workflow."
    else:
        try:
            r = requests.get(f"{FB_API}/me", params={"fields": "id,name", "access_token": token}, timeout=30)
            if r.status_code >= 400:
                state, reason = diagnose(r.status_code, r.text)
            else:
                me = r.json()
                if str(me.get("id")) != str(page):
                    state = "wrong"
                    reason = (f"WRONG TOKEN: it belongs to '{me.get('name')}' ({me.get('id')}), not the Bus Watch Page. "
                              "Pick the Page (not User) token in Graph API Explorer.")
                else:
                    state, reason = "ok", f"OK: Page token for {me.get('name')}"
                    try:   # is an Instagram business account linked, and can this token see it?
                        g = requests.get(f"{FB_API}/{page}", params={"fields": "instagram_business_account{id,username}",
                                                                     "access_token": token}, timeout=30)
                        acct = g.json().get("instagram_business_account") if g.status_code < 400 else None
                        tk["instagram"] = (f"linked: @{acct.get('username')}" if acct else
                                           "not linked (or token lacks instagram_basic)" if g.status_code < 400 else
                                           "can't check: " + diagnose(g.status_code, g.text)[1][:150])
                    except (requests.RequestException, ValueError):
                        pass
                    try:   # best effort: expiry date. Needs no extra permission; ignored if Facebook refuses.
                        d = requests.get(f"{FB_API}/debug_token", params={"input_token": token, "access_token": token},
                                         timeout=30).json().get("data", {})
                        exp = d.get("expires_at") or d.get("data_access_expires_at")
                        if d.get("expires_at") == 0:
                            expires = "never"
                        elif exp:
                            expires = dt.datetime.fromtimestamp(exp, SYD).isoformat(timespec="minutes")
                        if d.get("is_valid") is False:
                            state, reason = "dead", "TOKEN DEAD (Facebook says invalid): replace the FB_PAGE_TOKEN secret."
                        missing = {"pages_manage_posts", "pages_read_engagement"} - set(d.get("scopes") or [])
                        if d.get("scopes") and missing:
                            state = "perms"
                            reason = f"MISSING PERMISSION: {', '.join(sorted(missing))}. Regenerate the token with them."
                    except (requests.RequestException, ValueError, TypeError, OSError):
                        pass
        except requests.RequestException as e:
            state, reason = "down", f"COULD NOT REACH FACEBOOK ({e.__class__.__name__}): it retries."
    reason = re.sub(r"access_token=[^&\s\"]+", "access_token=***", reason)
    was = tk.get("state")
    if state in ("down", "limited") and was:
        # Not the token's fault; keep the last real verdict, just note the hiccup.
        tk.update(checked=now.isoformat(timespec="minutes"), hiccup=reason)
        return True
    if state != was:
        tk["since"] = now.isoformat(timespec="minutes")
    tk.update(state=state, checked=now.isoformat(timespec="minutes"), reason=reason)
    tk.pop("hiccup", None)
    if expires:
        tk["expires"] = expires
        try:
            if expires != "never" and (dt.datetime.fromisoformat(expires) - now).days < 7:
                tk["warning"] = f"Token expires {expires}: make a long-lived Page token before then."
            else:
                tk.pop("warning", None)
        except ValueError:
            pass
    if state == "ok" and was and was != "ok":
        today = now.date().isoformat()
        for k in [k for k in fb if k.endswith("_tries")]:
            fb[k].pop(today, None)
        fb["last_error"] = fb.get("last_error", "") and f"(cleared {tk['since']}: token working again) " + fb["last_error"][:120]
    return True


DUP_CHECK_MIN = 30   # minutes between read-only checks for double posts on the Facebook Page


def _fb_time(v):
    """Facebook gives times as '2026-12-04T06:30:00+0000' or a unix timestamp (stories). Returns a Sydney datetime."""
    try:
        if isinstance(v, (int, float)) or str(v).isdigit():
            return dt.datetime.fromtimestamp(int(v), SYD)
        return dt.datetime.strptime(str(v), "%Y-%m-%dT%H:%M:%S%z").astimezone(SYD)
    except (ValueError, TypeError, OSError):
        return None


def dup_check(fb, now):
    """Read-only: what's on the Facebook Page today, and is anything there twice? Never posts.
    Instagram is set to share to Facebook, and this code also posts to Facebook, so the same thing can land
    twice (e.g. the morning story). Writes fb['doubles'] = {checked, date, today, issues, note} into posted.json."""
    dc = fb.setdefault("doubles", {})
    try:
        if dc.get("checked") and (now - dt.datetime.fromisoformat(dc["checked"])).total_seconds() < DUP_CHECK_MIN * 60:
            return False
    except (ValueError, TypeError):
        pass
    page, token = (os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID), os.environ.get("FB_PAGE_TOKEN", "").strip()
    today = now.date()
    out = {"checked": now.isoformat(timespec="minutes"), "date": today.isoformat()}
    if not token:
        fb["doubles"] = {**out, "error": "no token"}
        return True

    def get(edge, fields):
        r = requests.get(f"{FB_API}/{page}/{edge}", params={"fields": fields, "limit": 50, "access_token": token}, timeout=30)
        if r.status_code >= 400:
            raise RuntimeError(f"{edge}: " + diagnose(r.status_code, r.text)[1][:120])
        return [x for x in r.json().get("data", []) if (_fb_time(x.get("created_time") or x.get("creation_time")) or now).date() == today]

    errors = []
    stories = posts = reels = None
    try:
        stories = [x for x in get("stories", "post_id,creation_time,media_type,status") if x.get("status", "PUBLISHED") == "PUBLISHED"]
    except (RuntimeError, requests.RequestException, ValueError) as e:
        errors.append(str(e)[:140])
    for edge in ("published_posts", "posts"):
        try:
            posts = get(edge, "message,created_time,status_type,permalink_url")
            break
        except (RuntimeError, requests.RequestException, ValueError) as e:
            errors.append(str(e)[:140])
    try:
        reels = get("video_reels", "id,description,created_time")
    except (RuntimeError, requests.RequestException, ValueError) as e:
        errors.append(str(e)[:140])

    issues, parts = [], []
    if stories is not None:
        parts.append(f"{len(stories)} stor{'y' if len(stories) == 1 else 'ies'}")
        if len(stories) > 1:
            issues.append(f"Morning story is on Facebook {len(stories)} times today (turn off story sharing in Instagram's Accounts Center, or stop the code posting the Facebook story)")
    if posts is not None:
        videos = [x for x in posts if "video" in (x.get("status_type") or "")]
        parts.append(f"{len(posts) - len(videos)} post{'' if len(posts) - len(videos) == 1 else 's'}")
        seen = Counter((x.get("message") or "").strip().split("\n")[0][:60] for x in posts)
        for line, k in seen.items():
            if line and k > 1:
                issues.append(f"Same post {k} times today: \"{line}\"")
    nreels = len(reels) if reels is not None else (len([x for x in posts if "video" in (x.get("status_type") or "")]) if posts is not None else None)
    if nreels is not None:
        parts.append(f"{nreels} reel{'' if nreels == 1 else 's'}")
        expected = 1 + (1 if fb.get("weekly") == today.isoformat() else 0)
        if nreels > expected:
            issues.append(f"{nreels} Reels on Facebook today (expected {expected}): one may be doubled")
    out["today"] = "Facebook today: " + (", ".join(parts) if parts else "couldn't read")
    out["issues"] = issues
    ig = (load_json(STATE).get("instagram") or {}).get("summary", "") if os.path.exists(STATE) else ""
    if nreels == 0 and fb.get("summary") == today.isoformat() and ig.startswith(today.isoformat()) and "reel" in ig and now.hour >= 19:
        out["note"] = "Today's Instagram Reel hasn't shown up on Facebook: Instagram's share-to-Facebook may skip posts made by the app"
    if errors and not parts:
        out["error"] = "; ".join(errors)[:300]
    elif errors:
        out["partial"] = "; ".join(errors)[:300]
    fb["doubles"] = out
    return True


def paused_until(today):
    """Auto posts paused from the admin page (data/social/paused.txt): '' if not paused, else
    'until YYYY-MM-DD' (that day included) or 'until resumed'."""
    try:
        with open(os.path.join(OUT_DIR, "paused.txt")) as fh:
            v = fh.read().strip()
    except OSError:
        return ""
    if v == "resumed" or not v:
        return ""
    if v == "indefinite":
        return "until resumed"
    return f"until {v}" if v >= today else ""


def skip_timelapse(today):
    """Skip just the Saturday time-lapse on the dates listed in data/social/skip_timelapse.txt (one YYYY-MM-DD
    a line). Other posts still go. Added 25 Dec 2026: owner asked to drop the 26 Dec time-lapse."""
    try:
        with open(os.path.join(OUT_DIR, "skip_timelapse.txt")) as fh:
            return today in fh.read().split()
    except OSError:
        return False


GROUPS_AT, GROUPS_UNTIL = (9, 0), 12
TIMELAPSE_DAY, TIMELAPSE_AT, TIMELAPSE_UNTIL = 5, (10, 0), 14   # Saturday 10am: last week's worst day as a 24h time-lapse


def post_timelapse(now):
    """Saturday extra Reel (11 Dec 2026): 24-hour time-lapse of the worst day (most cancelled) of the last 7,
    on Facebook + Instagram. Rendered by tools/manual/timelapse.py from the bus position log. True if posted."""
    global LAST_ERROR, IG_RESULT, LAST_PHOTO
    IG_RESULT, LAST_PHOTO = "", None
    import subprocess
    daily = {r["date"]: r for r in rows("history/r8_daily.csv")}
    days = [(now.date() - dt.timedelta(days=i)).isoformat() for i in range(1, 8)]
    days = [d for d in days if d in daily and os.path.exists(os.path.join(DATA, "history", "positions", f"{d}.csv"))]
    if not days:
        LAST_ERROR = "timelapse: no position logs for the last week"
        return False
    day = max(days, key=lambda d: (n(daily[d]["cancelled"]), d))
    r = daily[day]
    sched, cxl = n(r["scheduled"]), n(r["cancelled"])
    out = os.path.join(tempfile.gettempdir(), f"bw_timelapse_{day}.mp4")
    root = os.path.dirname(DATA)
    ref = new_ref("timelapse", now)   # made before rendering so it goes on the end card too
    res = subprocess.run([sys.executable, os.path.join(root, "tools", "manual", "timelapse.py"), root, day, out, "--ref", ref],
                         capture_output=True, text=True, timeout=900)
    if res.returncode != 0 or not os.path.exists(out):
        LAST_ERROR = "timelapse render: " + (res.stderr or res.stdout)[-200:]
        print(LAST_ERROR)
        return False
    cover = os.path.join(tempfile.gettempdir(), "bw_timelapse_cover.png")
    subprocess.run([card_styles._ffmpeg() or "ffmpeg", "-y", "-loglevel", "error", "-ss", "29", "-i", out, "-frames:v", "1", cover])
    d = dt.date.fromisoformat(day)
    wd = d.strftime("%A")
    text = "\n".join([
        f"🎬 Watch last {wd}'s buses, all 24 hours",
        "",
        f"{wd} {d.day} {d.strftime('%b')} was the worst day of the week: {cxl:,} of {sched:,} trips cancelled "
        f"(about {one_in(cxl, sched)}).",
        "Every dot is a bus. Every red ring is a cancelled trip, at the stop it should have left from.",
        "",
        f"💬 Did one of those red rings catch you out on {wd}? Tell us below 👇",
        "",
        "ℹ️ Worked out from Keolis's own live data, published by TfNSW as open data. Keolis Region 8, school & charter excluded.",
        f"👉 Live times and every route: {SITE}",
        FOLLOW])
    text = with_hashtags(text, "timelapse", 0, ref)
    ok = post_facebook_reel(out, text, cover if os.path.exists(cover) else None)
    if ok is None:
        ok = True
    if ok and not IG_SATURDAY:
        IG_RESULT = IG_OFF_NOTE
    elif ok:
        post_instagram_reel(None, text, lambda _o: out, "timelapse")
        save_copy("timelapse", text, True, text, cover if os.path.exists(cover) else out, ref,
                  {"day": day, "scheduled": sched, "cancelled": cxl})
    return ok


SAT_ROTATION = ("showdown", "route", "cdc")


def saturday_kind(day):
    """What the Saturday 10am slot posts on `day` (tools/saturday_posts.py, from 26 Dec 2026): the time-lapse on
    the last Saturday of the month (from Jan 2027), otherwise Suburb showdown -> Route of the week -> Keolis vs CDC
    in turn. Falls back to the time-lapse if the rotation code can't be loaded."""
    try:
        import saturday_posts
        return saturday_posts.kind_for(day)
    except Exception as exc:
        print("Saturday rotation not loaded:", type(exc).__name__, str(exc)[:150])
        return "timelapse"


def post_saturday(now, kind):
    """Saturday rotation post (owner's OK 25 Dec 2026): ticket card as a 14 s Reel with our own soft music on
    Facebook + Instagram, the card as a photo if the Facebook Reel clearly fails. True if posted."""
    global LAST_ERROR, IG_RESULT, LAST_PHOTO
    IG_RESULT, LAST_PHOTO = "", None
    import saturday_posts
    ref = new_ref(kind, now)
    P = saturday_posts.build(kind, now.date(), ref, os.path.join(tempfile.gettempdir(), "bw_saturday"))
    text = with_hashtags(P["text"], "saturday", 0, ref)
    ok = post_facebook_reel(P["mp4"], text, P["cover"]) if P["mp4"] else False
    if ok is None:   # may already be live: never post twice
        ok = True
    if ok and not IG_SATURDAY:
        IG_RESULT = IG_OFF_NOTE
    elif ok:
        post_instagram_reel(None, text, lambda _o: P["mp4"], kind)
    else:
        print("Saturday Reel didn't go up, posting the card as a photo")
        ok = post_facebook(text, P["png"])
        if ok and not IG_SATURDAY:
            IG_RESULT = IG_OFF_NOTE
        elif ok:
            post_instagram(kind, text)
    if ok:
        save_copy(kind, text, True, text, P["png"], ref, {"post": saturday_posts.NAMES[kind], **P["figures"]})
    return ok


REEL_V2 = True   # 27 Dec 2026: False = back to the old ticket Reel every day
# 27 Dec 2026 (owner's call): the Monday week in review drew the fewest views of anything as a Reel, so it goes
# up as a plain image post on Facebook and Instagram. It stays in the Monday group posts. False = Reel again.
WEEKLY_AS_IMAGE = True


def summary_slot(day):
    """'am' or 'pm' for a Reel day: the two-week test, otherwise evening."""
    return TIME_TEST.get(day.isoformat(), "pm")


def summary_window(now):
    """(start (h, m), stop hour) for today's daily Reel, or None on a non-Reel day."""
    if not REEL_V2:
        return (SUNDAY_POST_AT if now.weekday() == 6 else POST_AT), POST_UNTIL
    if now.weekday() not in REEL_DAYS:
        return None
    if summary_slot(now.date()) == "am":
        return MORNING_AT, MORNING_UNTIL
    return (SUNDAY_POST_AT if now.weekday() == 6 else POST_AT), POST_UNTIL


def big_day():
    """A non-Reel day still gets a post when today is Bad or Extremely bad, or a new record."""
    try:
        D = card_data()
        return D["score"] >= 3 or bool(D.get("record"))
    except Exception:
        return False


def log_time_test(P):
    """Remember when each daily Reel went out (morning or evening, which look) for tools/time_test.py."""
    path = os.path.join(OUT_DIR, "time_test.json")
    try:
        log = load_json(path)
    except (OSError, ValueError):
        log = []
    figs = P.get("figs") or {}
    now = dt.datetime.now(SYD)
    log.append({"date": now.date().isoformat(), "posted_at": now.isoformat(timespec="minutes"),
                "slot": "am" if now.hour < 12 else "pm", "test": now.date().isoformat() in TIME_TEST,
                "look": figs.get("look") or P.get("hook_type"), "ref": P.get("ref")})
    with open(path, "w") as fh:
        json.dump(log[-200:], fh, indent=1)


def auto():
    """Called every few minutes. Daily summary after POST_AT; week in review on Mondays after WEEKLY_AT.
    Each posts once, retrying a failed post up to MAX_TRIES times."""
    now = dt.datetime.now(SYD)
    try:
        with open(STATE) as fh:
            state = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        state = {}
    fb = state.setdefault("facebook", {})
    today = now.date().isoformat()
    due = []
    if now.weekday() == 0 and (now.hour, now.minute) >= WEEKLY_AT and now.hour < WEEKLY_UNTIL:
        due.append("weekly")
    if (now.hour, now.minute) >= STORY_AT and now.hour < STORY_UNTIL:
        due.append("story")
    win = summary_window(now)
    if win and win[0] <= (now.hour, now.minute) and now.hour < win[1]:
        due.append("summary")
    elif not win and POST_AT <= (now.hour, now.minute) and now.hour < POST_UNTIL and fb.get("summary") != today \
            and big_day():
        due.append("summary")   # not a Reel day, but a bad day: post anyway
    due = [k for k in due if posting_on(k, now.date())]   # 30 Dec 2026: daily stats off the Page too
    global WORST_POST
    WORST_POST = False
    if WORST_ALERT and "summary" not in due and fb.get("summary") != today \
            and (SUNDAY_POST_AT if now.weekday() == 6 else POST_AT) <= (now.hour, now.minute) and now.hour < POST_UNTIL:
        last = fb.get("worst_last", "")
        if not last or (now.date() - dt.date.fromisoformat(last)).days >= WORST_GAP_DAYS:
            try:
                if card_data()["score"] >= WORST_SCORE:
                    due.append("summary")
                    WORST_POST = True
            except Exception as exc:
                print("Worst-day check failed:", type(exc).__name__, str(exc)[:150])
    changed = token_check(fb, now)
    try:
        changed = dup_check(fb, now) or changed
    except Exception as exc:   # never let the check stop a post
        fb["doubles"] = {"checked": now.isoformat(timespec="minutes"), "error": f"{type(exc).__name__}: {str(exc)[:150]}"}
        changed = True
    run_now = os.path.join(OUT_DIR, "run_now.txt")   # one-off test: file holds summary / weekly / story
    forced = set()
    if os.path.exists(run_now):
        try:
            with open(run_now) as fh:
                forced = {k for k in fh.read().split() if k in ("summary", "weekly", "story", "timelapse") + SAT_ROTATION}
            os.remove(run_now)
        except OSError:
            pass
        due = list(forced)
        changed = True
    # 17 Dec 2026: ONE daily email at 9am (tools/daily_email.py): yesterday's report, the group posts to paste
    # (Mondays: last week's roundup) and anything other jobs queued (timetable changes, weekly numbers,
    # run-time reports), grouped by topic. Replaces the 9am group posts email and the 6:13pm report email.
    if GROUPS_AT <= (now.hour, now.minute) and now.hour < 23 and fb.get("report") != today \
            and fb.get("report_tries", {}).get(today, 0) < MAX_TRIES and os.environ.get("GMAIL_USER"):
        try:
            import daily_email
            gp = daily_email.send(now, fb.get("email_last"))
            if gp is not None:
                fb["report"] = today
                fb["email_last"] = now.isoformat(timespec="minutes")
                if gp:
                    fb["groups"] = today
                    fb["groups_refs"] = [x["ref"] for x in gp]
            else:
                fb["report_tries"] = {today: fb.get("report_tries", {}).get(today, 0) + 1}
        except Exception as exc:
            print("Daily email failed:", type(exc).__name__, str(exc)[:200])
            fb["report_tries"] = {today: fb.get("report_tries", {}).get(today, 0) + 1}
        changed = True
    # Saturday 10am slot (state key "timelapse" = the slot): from 26 Dec 2026 a rotation, see saturday_kind()
    sat_forced = [k for k in ("timelapse",) + SAT_ROTATION if k in forced]
    sat_kind = sat_forced[0] if sat_forced else (saturday_kind(now.date()) if now.weekday() == TIMELAPSE_DAY else None)
    if configured() and sat_kind and (sat_forced or posting_on(sat_kind, now.date())) and (sat_forced or TIMELAPSE_AT <= (now.hour, now.minute) and now.hour < TIMELAPSE_UNTIL) \
            and (fb.get("timelapse") != today or sat_forced) \
            and fb.get("timelapse_tries", {}).get(today, 0) < MAX_TRIES \
            and not ((paused_until(today) or (sat_kind == "timelapse" and skip_timelapse(today))) and not sat_forced):
        err = ""
        try:
            ok = post_timelapse(now) if sat_kind == "timelapse" else post_saturday(now, sat_kind)
        except BaseException as exc:   # SystemExit = no figures yet: count it as a failed try
            if isinstance(exc, KeyboardInterrupt):
                raise
            ok, err = False, f"{type(exc).__name__}: {str(exc)[:150]}"
        if ok:
            fb["timelapse"] = today
            fb["saturday_post"] = f"{now.isoformat(timespec='minutes')} {sat_kind}"
            if IG_RESULT:
                state.setdefault("instagram", {})["timelapse"] = f"{now.isoformat(timespec='minutes')} {IG_RESULT}"
        else:
            fb["timelapse_tries"] = {today: fb.get("timelapse_tries", {}).get(today, 0) + 1}
            fb["last_error"] = f"{now.isoformat(timespec='minutes')} saturday {sat_kind}: {err or LAST_ERROR}"
        changed = True
        due = [k for k in due if k not in ("timelapse",) + SAT_ROTATION]
    if fb.get("records_checked") != today and now.hour >= 1:   # log yesterday's record, if it was one
        try:
            log_records(now)
        except Exception as exc:
            print("Record log failed:", type(exc).__name__, str(exc)[:150])
        fb["records_checked"] = today
        changed = True
    if not configured():
        due = []   # no token: record it in posted.json, don't try to post
    pause = paused_until(today)
    if pause and not forced:   # paused from the admin page; "post now" still works
        if due:
            print(f"Auto posts paused ({pause}); skipping {', '.join(due)}")
        due = []
    appr = fb.setdefault("approval", {})
    if configured() and not (pause and not forced):   # waiting for an OK: keep checking after the post window closes
        due += [k for k, a in appr.items() if a.get("day") == today and a.get("status") in ("waiting", "approved") and k not in due]
    for kind in due:
        tries = fb.get(f"{kind}_tries", {}).get(today, 0)
        if kind not in forced and (fb.get(kind) == today or tries >= MAX_TRIES):
            continue
        try:
            can_ask = bool(os.environ.get("GMAIL_USER") and os.environ.get("GMAIL_APP_PASSWORD"))
            if kind in forced or not approval_on() or (not can_ask and appr.get(kind, {}).get("day") != today):
                if not can_ask and approval_on() and kind not in forced:
                    print("Approval wanted but no email login in this job: posting as before")
                ok = publish(kind)
            else:
                a = appr.get(kind, {})
                if a.get("day") != today:   # first time due today: make it, freeze it, ask
                    P = save_pending(build(kind))
                    aid = f"{now:%d%m%y}-{kind}"
                    dl = now + dt.timedelta(hours=APPROVE_WAIT_H)
                    asked = ask_approval(P, aid, dl)
                    appr[kind] = {"day": today, "id": aid, "ref": P["ref"], "asked": now.isoformat(timespec="minutes"),
                                  "until": dl.isoformat(timespec="minutes"), "status": "waiting" if asked else "ask failed"}
                    changed = True
                    if not asked:
                        fb[f"{kind}_tries"] = {today: tries + 1}
                        fb["last_error"] = f"{now.isoformat(timespec='minutes')} {kind}: approval email not sent"
                        appr[kind]["day"] = ""   # try asking again next run
                    continue
                if a.get("status") not in ("waiting", "approved"):
                    continue
                ans = "yes" if a["status"] == "approved" else approval_answer(a["id"])   # approved = retry a failed send
                if ans == "no":
                    a.update(status="skipped (you said no)", at=now.isoformat(timespec="minutes"))
                    fb[kind] = today
                    changed = True
                    continue
                if ans != "yes":
                    if now > dt.datetime.fromisoformat(a["until"]):
                        a.update(status="not posted (no reply in time)", at=now.isoformat(timespec="minutes"))
                        fb[kind] = today
                        changed = True
                    continue
                a.update(status="approved", at=now.isoformat(timespec="minutes"))
                changed = True
                ok = send(load_pending(kind))
                if ok:
                    a["status"] = "approved and posted"
        except SystemExit as e:  # no figures yet
            print(e)
            ok = False
        if ok:
            fb[kind] = today
            if kind == "summary" and WORST_POST:
                fb["worst_last"] = today
            if FB_NOTE:
                fb[f"{kind}_format"] = f"{now.isoformat(timespec='minutes')} {FB_NOTE}"
            if IG_RESULT:
                state.setdefault("instagram", {})[kind] = f"{now.isoformat(timespec='minutes')} {IG_RESULT}"
            if kind in forced:
                fb[f"{kind}_test"] = f"{now.isoformat(timespec='minutes')} posted on request"
        else:
            fb[f"{kind}_tries"] = {today: tries + 1}
            fb["last_error"] = f"{now.isoformat(timespec='minutes')} {kind}: {explain(LAST_ERROR) if LAST_ERROR else 'no figures yet'}"
            if LAST_ERROR and "TOKEN DEAD" in fb["last_error"]:
                fb.setdefault("token", {}).update(state="dead", since=now.isoformat(timespec="minutes"),
                                                  reason=explain(LAST_ERROR), checked=now.isoformat(timespec="minutes"))
        changed = True
    if changed:
        os.makedirs(OUT_DIR, exist_ok=True)
        with open(STATE, "w") as fh:
            json.dump(state, fh, indent=1)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "auto"
    dry = "--dry-run" in sys.argv
    if mode == "auto":
        return auto()
    if not configured() and not dry:
        sys.exit("The Facebook Page isn't set up yet (add the FB_PAGE_ID and FB_PAGE_TOKEN secrets first).")
    if not publish(mode if mode in ("summary", "weekly", "story") else "summary", dry=dry):
        sys.exit(1)


if __name__ == "__main__":
    main()
