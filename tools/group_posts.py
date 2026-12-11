"""Daily Facebook GROUP posts for Northern Beaches Bus Watch (added 11 Dec 2026, owner's request).

Every morning (9am, called from post_social.py auto) this makes one card + one pastable post for each local
group, from YESTERDAY's whole-day figures for that area's Keolis Region 8 routes, then emails them all to the
Bus Watch inbox so they can be pasted into the groups by hand. Nothing is posted automatically.

Standard hand-made card layout (tools/manual/card_template.py), receipt refs BW-<ddmmyy>-<HHMM>-H..H5,
logged in data/social/copies/log.json (kind "manual", status "made").
  python tools/group_posts.py            -> make today's set, no email (prints the texts)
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
FOLLOW = "👍 Follow Northern Beaches Bus Watch so you don't miss tomorrow's numbers 🚌"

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
    {"key": "pittwater", "group": "Narrabeen, Mona Vale & Pittwater", "area": "Narrabeen–Palm Beach",
     "routes": ["B1", "BN1", "155", "156", "181X", "182", "185", "190X", "191", "192", "199"],
     "open": "🌊 Narrabeen, Mona Vale & Pittwater buses yesterday ({day})"},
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


def area_figures(g, routes_rows, day):
    keep = (lambda r: True) if g["routes"] is None else (lambda r: r["route"] in g["routes"])
    d = [r for r in routes_rows if r["date"] == day.isoformat() and keep(r)]
    wk = {(day - dt.timedelta(days=i)).isoformat() for i in range(7)}
    w = [r for r in routes_rows if r["date"] in wk and r["date"] >= DATA_START.isoformat() and keep(r)]
    by = {}
    for r in d:
        by.setdefault(r["route"], []).append(r)
    per = {rt: agg(v) for rt, v in by.items()}
    worst_c = max(((rt, t) for rt, t in per.items() if t["c"]), key=lambda x: (x[1]["c"], x[1]["c"] / max(1, x[1]["s"])), default=None)
    late_c = [(rt, t) for rt, t in per.items() if t["o"] >= 15]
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


def question(g, A, i):
    d = A["day"]
    cx = 100 * d["c"] / d["s"] if d["s"] else 0
    ot = 100 * d["on"] / d["o"] if d["o"] else 100
    cb, lb = band(round(cx, 1), [1, 3, 6, 10], True), band(round(ot, 1), [95, 90, 85, 75], False)
    wc = A["worst_c"]
    big_cxl = wc and wc[1]["c"] >= 3 and wc[1]["c"] / max(1, wc[1]["s"]) >= 0.05   # one route clearly hit hard
    if lb >= 1 and lb >= cb and A["worst_l"] and not big_cxl:
        r = A["worst_l"][0]
        opts = [f"💬 Was your {r} running late yesterday? How late? Tell us below 👇",
                f"💬 {r} riders, how late was your bus yesterday? 👇",
                f"💬 Did a late {r} make you late yesterday? Drop it in the comments 👇"]
    elif (cb >= 1 or big_cxl) and A["worst_c"]:
        r = A["worst_c"][0]
        opts = [f"💬 Did a cancelled {r} leave you stranded yesterday? What time? 👇",
                f"💬 Was your {r} cancelled yesterday? Tell us when 👇",
                f"💬 {r} riders, did a cancellation catch you out yesterday? 👇"]
    else:
        opts = [f"💬 How's your bus been this week, {g['area']}? Tell us below 👇",
                "💬 Which route do you catch, and is it usually on time? 👇",
                "💬 Any bus dramas lately, or smooth sailing? Let us know 👇"]
    return opts[i % len(opts)]


def draw(g, A, day, ref, path, wx=None):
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
    title = f"{g['area']} buses yesterday"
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
    row("DAY & TIME", f"{day.strftime('%a %-d %b %Y')} · whole day", NAVY, 40)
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
    if wx:   # yesterday's weather, context only (11 Dec 2026)
        row("WEATHER", f"{wx['label']}", NAVY, 40)
    line()
    row("LAST 7 DAYS", f"{w['c']:,} cancelled · {one_in(w['c'], w['s'])}", GREY, 40)
    row("REF", ref, t["muted"], 34)
    foot = "Northern Beaches bus network (Keolis Region 8) · School & charter excluded · Data: TfNSW"
    dr.text((540, 1245), foot, font=fit(dr, foot, "SemiBold", 26, 980), fill=t["foot"], anchor="mm")
    dr.text((540, 1295), SITE, font=F(34, "Black"), fill=NAVY, anchor="mm")
    im.convert("RGB").save(path)


def text_for(g, A, day, ref, i, wx=None):
    d, w = A["day"], A["week"]
    dd = day.strftime("%a %-d %b")
    where = "on the Beaches" if g["routes"] is None else f"on {g['area']} routes"
    _, nm, _c = score(A)
    lines = [g["open"].format(day=dd), "", f"{'✅' if nm == 'Good' else '🟡' if nm == 'Fair' else '🟠' if nm == 'Poor' else '🔴'} Service: {nm}", ""]
    if d["c"]:
        lines.append(f"{d['c']:,} of {d['s']:,} trips {where} were cancelled, about {one_in(d['c'], d['s'])}.")
    else:
        lines.append(f"Not one trip cancelled {where} 🙌 ({d['s']:,} trips due).")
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
        lines.append(f"{wx['emoji']} Weather yesterday: {wx['label']}")
    if g["routes"] is not None:
        lines += ["", "Routes counted: " + ", ".join(A["routes"])]
    lines += ["", question(g, A, i), "",
              "Worked out from Keolis's own live data, published by TfNSW as open data. School & charter excluded.", FOLLOW, "", f"🧾 Ref {ref}"]
    return caption_fit.fit("\n".join(lines))


def make_all(now=None):
    now = now or dt.datetime.now(SYD)
    day = now.date() - dt.timedelta(days=1)
    routes_rows = rows("history/r8_routes_daily.csv")
    try:
        upd = json.load(open(os.path.join(DATA, "summary.json")))["updated"]
        hhmm = dt.datetime.fromisoformat(upd).astimezone(SYD).strftime("%H%M")
    except Exception:
        hhmm = now.strftime("%H%M")
    base = f"BW-{now:%d%m%y}-{hhmm}-H"
    os.makedirs(COPIES, exist_ok=True)
    out = []
    wx = weather.day(day)
    for k, g in enumerate(GROUPS):
        ref = base if k == 0 else f"{base}{k + 1}"
        A = area_figures(g, routes_rows, day)
        if not A["day"]["s"]:
            continue
        img = os.path.join(COPIES, f"{ref}.png")
        draw(g, A, day, ref, img, wx)
        txt = text_for(g, A, day, ref, day.toordinal() + k, wx)
        out.append({"group": g["group"], "ref": ref, "image": img, "text": txt,
                    "comment": f"Live times and every route 👉 {SITE}",
                    "figures": {"day": day.isoformat(), **{f"day_{a}": b for a, b in A["day"].items()},
                                **{f"week_{a}": b for a, b in A["week"].items()},
                                "worst_cancelled": A["worst_c"][0] if A["worst_c"] else "",
                                "worst_late": A["worst_l"][0] if A["worst_l"] else ""}})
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
        log.insert(0, {"id": x["ref"], "ref": x["ref"], "kind": "manual", "status": "made for groups, paste by hand",
                       "group": x["group"], "posted_at": now.isoformat(timespec="minutes"),
                       "facebook_text": x["text"], "facebook_has_image": True,
                       "image": os.path.basename(x["image"]), "figures": x["figures"]})
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(log, fh, indent=1, ensure_ascii=False)


def email(posts, now):
    import html
    import smtplib
    from email.message import EmailMessage
    from email.utils import make_msgid
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        print("No GMAIL_USER / GMAIL_APP_PASSWORD: not emailed")
        return False
    m = EmailMessage()
    m["Subject"] = "Daily group posts"
    m["From"] = f"Bus Watch <{user}>"
    m["To"] = os.environ.get("REPORT_TO") or "nbbuswatch@gmail.com"   # Bus Watch inbox, not the sending account
    plain, parts, cids = [], [], []
    for x in posts:
        cid = make_msgid()
        cids.append(cid)
        plain += [f"== {x['group']} ==", x["text"], "", "First comment:", x["comment"], "", ""]
        parts.append(f"<h2 style='font-family:sans-serif'>{html.escape(x['group'])}</h2>"
                     f"<img src='cid:{cid[1:-1]}' width='360' style='border-radius:8px'><br>"
                     f"<p style='font-family:sans-serif;color:#555'>Post text (hold to copy):</p>"
                     f"<pre style='white-space:pre-wrap;font-size:15px;background:#f4f6f8;padding:10px'>{html.escape(x['text'])}</pre>"
                     f"<p style='font-family:sans-serif;color:#555'>First comment:</p>"
                     f"<pre style='white-space:pre-wrap;font-size:15px;background:#f4f6f8;padding:10px'>{html.escape(x['comment'])}</pre><hr>")
    m.set_content("\n".join(plain))
    m.add_alternative("<div>" + "".join(parts) + "</div>", subtype="html")
    htmlpart = m.get_payload()[1]
    for x, cid in zip(posts, cids):
        with open(x["image"], "rb") as fh:
            htmlpart.add_related(fh.read(), maintype="image", subtype="png", cid=cid, filename=f"{x['ref']}.png")
    for x in posts:   # also as plain attachments, easy to save to the phone
        with open(x["image"], "rb") as fh:
            m.add_attachment(fh.read(), maintype="image", subtype="png", filename=f"{x['group']} {x['ref']}.png")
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
