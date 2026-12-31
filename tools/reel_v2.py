"""Simple daily Reel (27 Dec 2026, owner's call after the Business Suite numbers).

Why: since about 5 Dec Facebook stopped showing the daily Reels to non-followers; on the 16 s Reels about
half the viewers left by second 4. The audience is mostly 45+. So the daily Reel is now:
  * about 10 seconds, three plain slides, the headline readable from the very first frame
  * big plain text, little on screen (key content inside y 250-1540, x 70-950, clear of the app overlays)
  * a different look each time: "wait" (longest wait, orange), "count" (trips cancelled, blue),
    "route" (worst route, slate) and "useful" (how to use the site, green)
  * only on Tue, Thu and Sun (Thu = a "useful" Reel), see post_social.REEL_DAYS

build(ps, ref, img, morning) returns the same dict post_social.build() returns, so send() and the
approval flow work unchanged. ps is the post_social module (passed in to avoid a circular import).
Owner's rules kept: no driver, bus or single run; no early running; no school runs; captions 400 chars max.
"""
import datetime as dt
import json
import os
import random
import subprocess
import tempfile

from PIL import Image, ImageDraw

import card_styles as cs
from card_styles import F, fit, mix, card, bus, NAVY, GREY, RATINGS, SITE, FOOT

W, H = 1080, 1920
FPS, SECS = 24, 10.0
LOOKS = {
    "count":  dict(bg="#cfe4ff", paper="#fffdf7", acc="#1f5fbf", muted="#6f7f92"),
    "wait":   dict(bg="#ffd9b8", paper="#fffaf2", acc="#d0541a", muted="#86735f"),
    "route":  dict(bg="#dde3ee", paper="#fdfdfb", acc="#2c3e5c", muted="#6c7789"),
    "useful": dict(bg="#cdeed9", paper="#fbfffc", acc="#12804a", muted="#5f7a6a"),
}
X0, Y0, X1, Y1 = 70, 150, 1010, 1600   # the card
CX = 540

# Easy questions: one word or one tap to answer (owner's IG/FB review, 27 Dec 2026)
QUESTIONS = [
    "Ever waited over an hour for a bus? 🙋",
    "Did your bus turn up today? Yes or no 👇",
    "Which route do you catch? 👇",
    "Morning or evening, when are your buses worse? 👇",
    "Out of 10, how are your buses going this week? 👇",
]
USEFUL_QUESTIONS = ["Would you use this? Yes or no 👇", "Which route do you catch? 👇", "Ever been caught out by a cancelled bus? 🙋"]
ALERTS = "🔔 Free alerts when your bus is cancelled: https://nbbuswatch.github.io/#alerts"

# "Useful" Reels: what the site does, in plain words. Each is (hook, slide 2 lines, slide 3 lines, caption line).
USEFUL = [
    ("alerts", ["Bus cancelled and", "nobody told you?"], ["Save your bus in", "the Alerts tab"],
     ["Your phone pings", "if it's cancelled"],
     "Save the bus you catch in the Alerts tab and your phone gets a ping if it's cancelled, and again if it's put back on. Free, no sign-up."),
    ("nextbus", ["Is your bus", "actually coming?"], ["Open Next bus,", "pick your route"],
     ["Cancelled trips", "show in red"],
     "Open Next bus, pick your route and direction, and see today's buses with live status. Cancelled trips show in red."),
    ("route", ["How often is your", "bus cancelled?"], ["Every route has", "its own page"],
     ["See its last", "few weeks, day by day"],
     "Every route has its own page with a day-by-day chart, so you can see how your bus has been going."),
]


def _rng(day):
    return random.Random(f"reel-{day.isoformat()}")


def _gap_today(ps):
    try:
        gaps = [g for g in (ps.load_json(os.path.join(ps.DATA, "live.json")).get("gaps") or []) if g.get("gap_min")]
    except (OSError, ValueError):
        return None
    g = max(gaps, key=lambda g: g["gap_min"], default=None)
    if not g or g["gap_min"] < 30:
        return None
    return {"min": int(g["gap_min"]), "route": str(g["route"]), "to": g.get("headsign") or "",
            "normal": round(g["normal_min"]) if g.get("normal_min") else None}


def _gap_day(row):
    m = ps_n(row.get("longest_gap_min"))
    if m < 30:
        return None
    rt, _, to = (row.get("longest_gap_route") or "").partition(" to ")
    return {"min": m, "route": rt.strip(), "to": to.strip(), "normal": None} if rt.strip() else None


def ps_n(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def facts(ps, day, live):
    """Figures for one day. live=True: today so far (longest wait from live.json); else the whole day."""
    daily = ps.rows("history/r8_daily.csv")
    routes = ps.rows("history/r8_routes_daily.csv")
    d = ps.period(daily, routes, {day.isoformat()})
    if not d["sched"]:
        raise SystemExit(f"No figures for {day} yet; nothing to post.")
    w = ps.period(daily, routes, {(day - dt.timedelta(days=i)).isoformat() for i in range(7)})
    row = next((r for r in daily if r["date"] == day.isoformat()), {})
    score = ps.rating(d)[0]
    name, col = RATINGS[min(int(score), 4)]
    return {"day": day, "live": live, "cxl": d["cxl"], "sched": d["sched"], "one_in": ps.one_in(d["cxl"], d["sched"]),
            "worst": d["worst"], "gap": _gap_today(ps) if live else _gap_day(row), "score": score, "rating": name,
            "rcol": col, "wk_cxl": w["cxl"], "wk_one_in": ps.one_in(w["cxl"], w["sched"]),
            "record": ps.record_day(daily, day, d["cxl"])}


def pick_look(f, day, wday):
    """Which look today. The longest wait leads most often (the only shared post in Dec was a long wait)."""
    gap, worst = f["gap"], f["worst"]
    if f["record"] or not f["cxl"]:
        return "count"
    opts = []
    if gap and gap["min"] >= 45:
        opts += ["wait"] * 3
    if worst and worst[1] >= 3 and "&" not in worst[0]:
        opts += ["route"]
    opts += ["count"] * (1 if opts else 2)
    return _rng(day).choice(opts)


def when_label(f):
    d = f["day"]
    return ("TODAY SO FAR" if f["live"] else "YESTERDAY") + "  ·  " + d.strftime("%a %-d %b").upper()


def slides_for(look, f=None, useful=None):
    """Three slides as dicts: kicker, lines [(text, size, colour key)], face, cta."""
    if look == "useful":
        _, s1, s2, s3, _ = useful
        return [{"kicker": "HANDY TIP", "lines": [(s1[0], 104, "navy"), (s1[1], 104, "navy")]},
                {"kicker": "HOW IT WORKS", "lines": [(s2[0], 96, "acc"), (s2[1], 96, "acc")]},
                {"kicker": "", "lines": [(s3[0], 92, "navy"), (s3[1], 92, "navy")], "cta": True}]
    gap, worst = f["gap"], f["worst"]
    rest = "so far" if f["live"] else ""
    count_lines = ([(f"{f['cxl']:,} of {f['sched']:,}", 150, "rate"), ("trips cancelled", 80, "navy"),
                    (f"about {f['one_in']}", 64, "muted")] if f["cxl"] else
                   [("No trips", 140, "rate"), ("cancelled", 140, "rate"), (rest or "all day", 64, "muted")])
    if look == "wait":
        to = f"to {gap['to']}" if gap["to"] else ""
        s1 = {"kicker": when_label(f), "lines": [(f"{gap['min']} min", 190, "acc"), ("wait for a", 76, "navy"),
                                                  (gap["route"], 150, "navy"), (to, 60, "muted")]}
        s2 = {"kicker": "ACROSS THE BEACHES", "lines": count_lines, "face": True}
    elif look == "route":
        s1 = {"kicker": when_label(f), "lines": [("Worst route", 84, "navy"), (worst[0], 220, "acc"),
                                                  (f"{worst[1]} trips cancelled", 70, "navy")]}
        s2 = {"kicker": "ACROSS THE BEACHES", "lines": count_lines, "face": True}
    else:
        s1 = {"kicker": when_label(f), "lines": count_lines, "face": True}
        extra = ([(f"Longest wait", 70, "muted"), (f"{gap['min']} min", 150, "acc"), (f"for a {gap['route']}", 76, "navy")]
                 if gap else [("Last 7 days", 70, "muted"), (f"{f['wk_cxl']:,}", 160, "acc"), ("trips cancelled", 76, "navy")])
        s2 = {"kicker": "ALSO", "lines": extra}
    s3 = {"kicker": "", "lines": [("Get a free ping", 92, "navy"), ("when your bus", 92, "navy"), ("is cancelled", 92, "navy")],
          "cta": True}
    return [s1, s2, s3]


def _bell(d, cx, cy, s, col):
    d.pieslice((cx - s, cy - s, cx + s, cy + s * 1.1), 180, 360, fill=col)
    d.rectangle((cx - s, cy, cx + s, cy + s * 0.75), fill=col)
    d.rounded_rectangle((cx - s * 1.3, cy + s * 0.7, cx + s * 1.3, cy + s * 0.95), int(s * 0.12), fill=col)
    d.ellipse((cx - s * 0.28, cy + s * 0.95, cx + s * 0.28, cy + s * 1.45), fill=col)
    d.ellipse((cx - s * 0.18, cy - s * 1.28, cx + s * 0.18, cy - s * 0.92), fill=col)


def _base(t, ref):
    im = Image.new("RGBA", (W, H), t["bg"])
    d = ImageDraw.Draw(im)
    for y in range(0, W + H, 60):
        d.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
    card(im, (X0, Y0, X1, Y1), 36, t["paper"], 22, 10, 60)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((X0, Y0, X1, Y0 + 110), 36, fill=t["acc"])
    d.rectangle((X0, Y0 + 55, X1, Y0 + 110), fill=t["acc"])
    bus(d, X0 + 45, Y0 + 33, 30, "white", t["acc"], "white", None)
    d.text((X0 + 130, Y0 + 55), "NORTHERN BEACHES BUSES", font=fit(d, "NORTHERN BEACHES BUSES", "Black", 38, 720),
           fill="white", anchor="lm")
    yb = Y1 - 80
    d.line((X0 + 55, yb, X1 - 55, yb), fill=mix(t["paper"], NAVY, .15), width=3)
    d.text((X0 + 55, yb + 40), "REF", font=F(28, "Bold"), fill=t["muted"], anchor="lm")
    d.text((X1 - 55, yb + 40), ref or "", font=F(34, "Black"), fill=t["muted"], anchor="rm")
    d.text((CX, 1665), SITE, font=F(40, "ExtraBold"), fill=NAVY, anchor="mm")
    d.text((CX, 1715), FOOT, font=fit(d, FOOT, "SemiBold", 22, 1000), fill=GREY, anchor="mm")
    return im


def _draw_slide(im, t, s, f, count_frac=1.0):
    d = ImageDraw.Draw(im)
    col = {"navy": NAVY, "acc": t["acc"], "muted": t["muted"], "rate": (f or {}).get("rcol", t["acc"])}
    top, bottom = Y0 + 150, Y1 - 110
    if s.get("kicker"):
        d.text((CX, top + 20), s["kicker"], font=fit(d, s["kicker"], "Bold", 40, 820), fill=t["muted"], anchor="mm")
        top += 70
    face = None
    if s.get("face") and f:
        mood = 5 if f.get("record") else min(4, int(f["score"]))
        face = cs.surfer_face(mood * min(1.0, count_frac), 240, None)
    lines = [(txt, sz, c) for txt, sz, c in s["lines"] if txt]
    if count_frac < 1 and f and lines and lines[0][2] == "rate" and f["cxl"]:   # count ticks up fast
        shown = round(f["cxl"] * (1 - (1 - count_frac) ** 3))
        lines[0] = (f"{shown:,} of {f['sched']:,}", lines[0][1], "rate")
    fonts = [fit(d, txt, "Black" if sz >= 120 else "ExtraBold", sz, 860) for txt, sz, _ in lines]
    heights = [fo.size * 1.18 for fo in fonts]
    block = sum(heights) + (270 if face else 0) + (260 if s.get("cta") else 0)
    y = top + max(0, (bottom - top - block) / 2)
    if face:
        im.paste(face, (int(CX - 120), int(y)), face)
        y += 270
    for (txt, _, c), fo, h in zip(lines, fonts, heights):
        d.text((CX, y + h / 2), txt, font=fo, fill=col[c], anchor="mm")
        y += h
    if s.get("cta"):
        _bell(d, CX, int(y + 75), 34, t["acc"])
        y += 145
        d.rounded_rectangle((CX - 400, y, CX + 400, y + 100), 50, fill=t["acc"])
        d.text((CX, y + 50), "nbbuswatch.github.io", font=fit(d, "nbbuswatch.github.io", "Black", 60, 740), fill="white",
               anchor="mm")
        d.text((CX, y + 150), "Free · open the Alerts tab", font=F(44, "Bold"), fill=NAVY, anchor="mm")
    return im


def narration(look, f, useful=None):
    """What the voice says (27 Dec 2026): the same facts as the slides, short enough for about 10 s."""
    cta = "Get a free alert when your bus is cancelled. Link in the post."
    if look == "useful":
        return " ".join([" ".join(useful[1]), " ".join(useful[2]) + ".", " ".join(useful[3]) + ".",
                         "It's free. Link in the post."]).replace("?.", "?").replace("..", ".")
    when = "today" if f["live"] else "yesterday"
    so_far = " so far" if f["live"] else ""
    gap, worst = f["gap"], f["worst"]
    n = f["cxl"]
    count = (f"{n} trip{'' if n == 1 else 's'} cancelled{so_far}." if n else f"No trips cancelled {when}{so_far}.")
    if look == "wait":
        to = f" to {gap['to']}" if gap["to"] else ""
        return f"{gap['min']} minute wait for a {gap['route']}{to} {when}. {count} {cta}"
    if look == "route":
        return f"The {worst[0]} was the worst route {when}, with {worst[1]} trips cancelled. {cta}"
    extra = f" Longest wait, {gap['min']} minutes for a {gap['route']}." if gap else ""
    lead = f"{n} trips cancelled on the Beaches buses {when}{so_far}, about {f['one_in']}." if n else count
    return f"{lead}{extra} {cta}"


def _duration(exe, path):
    import re as _re
    r = subprocess.run([exe, "-i", path], capture_output=True, text=True)
    m = _re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr or "")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def render(look, slides, f, ref, out_mp4, cover, voice=None):
    """About 10 s video: slide 1 shows at once (headline from the first frame), short crossfades.
    voice: an mp3 voice-over (tools/voice.py); the video stretches a little if the voice runs longer, and
    replaces the music. No voice = soft music as before."""
    t = LOOKS[look]
    base = _base(t, ref)
    imgs = [_draw_slide(base.copy(), t, s, f) for s in slides]
    imgs[0].convert("RGB").save(cover, "PNG", optimize=True)
    exe = cs._ffmpeg()
    if not exe:
        return None
    secs = SECS
    if voice:
        secs = max(SECS, round(_duration(exe, voice) + 0.8, 2))
    n = int(FPS * secs)
    cut = [0, int(n * 0.34), int(n * 0.68), n]
    xf, tick = int(FPS * 0.3), int(FPS * 0.7)
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(n):
            k = 0 if i < cut[1] else 1 if i < cut[2] else 2
            j = i - cut[k]
            if slides[k].get("face") and k > 0 and j < tick:   # count ticks up when its slide arrives
                fr = _draw_slide(base.copy(), t, slides[k], f, j / tick)
            else:
                fr = imgs[k]
            if k > 0 and j < xf:
                fr = Image.blend(imgs[k - 1].convert("RGB"), fr.convert("RGB"), j / xf)
            fr.convert("RGB").save(os.path.join(tmp, f"f{i:04d}.png"), compress_level=1)
        audio = (["-i", voice], f"adelay=250|250,apad,afade=t=out:st={secs - 0.6:.1f}:d=0.6") if voice else \
                (cs._music_input(), f"afade=t=out:st={secs - 1.2:.1f}:d=1.2")
        cmd = [exe, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "f%04d.png"),
               *audio[0], "-af", audio[1], "-vf", "format=yuv420p",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "128k",
               "-shortest", "-movflags", "+faststart", out_mp4]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(out_mp4):
            print("simple reel not made:", (r.stderr or "")[-300:])
            return None
    return out_mp4


def caption(look, f, ref, useful=None, day=None):
    """Short caption: headline, one fact, an easy question, the alerts line, receipt, local hashtags."""
    day = day or f["day"]
    r = _rng(day)
    if look == "useful":
        hook = "📲 " + " ".join(useful[1])
        lines = [hook, "", useful[4], "", "💬 " + r.choice(USEFUL_QUESTIONS), share_line(None)]
    else:
        gap, worst = f["gap"], f["worst"]
        when = "today" if f["live"] else "yesterday"
        so_far = " so far" if f["live"] else ""
        count = (f"{f['cxl']:,} of {f['sched']:,} trips cancelled {when}{so_far} (about {f['one_in']})."
                 if f["cxl"] else f"No trips cancelled {when}{so_far} 🙌")
        if look == "wait":
            to = f" to {gap['to']}" if gap["to"] else ""
            hook = f"🚨 {gap['min']} min wait for a {gap['route']}{to} {when}"
            body = [count]
        elif look == "route":
            hook = f"🚩 The {worst[0]} was the worst route {when}: {worst[1]} trips cancelled"
            body = [count]
        else:
            hook = ("✅ " if f["score"] < 2 else "🚨 ") + count
            body = [f"⏳ Longest wait: {gap['min']} min for a {gap['route']}." if gap else
                    f"📅 Last 7 days: {f['wk_cxl']:,} cancelled (about {f['wk_one_in']} trips)."]
        route = (gap or {}).get("route") if look == "wait" else worst[0] if look == "route" and worst else None
        lines = [hook, ""] + body + ["", "💬 " + r.choice(QUESTIONS), share_line(route)]
    return "\n".join(lines + ["", ALERTS])


def share_line(route):
    """27 Dec 2026 (owner's call): ask outright for a share; one share into a local group beat a week of posts."""
    if route and "&" not in str(route):
        return f"📤 Know someone who catches the {route}? Send them this."
    return "📤 Know someone who catches a Beaches bus? Send them this."


def vo_credit_in(text):
    return "🎙️ Voice: ElevenLabs" in text


def useful_topic(day):
    k = (day.toordinal() // 7) % len(USEFUL)   # a different topic each week
    return USEFUL[k]


def build(ps, ref, img, morning, kind="summary", useful=False):
    """Make the post. morning=True: yesterday's whole day (the 8am test slot); else today so far."""
    now = dt.datetime.now(ps.SYD)
    day = now.date() - dt.timedelta(days=1) if morning else now.date()
    reel = os.path.join(ps.OUT_DIR, "daily_reel.mp4")
    cover = os.path.join(ps.OUT_DIR, f"{kind}_reel_cover.png")
    if useful:
        topic = useful_topic(now.date())
        look, f, D = "useful", None, {"when": now.strftime("%A %-d %B %Y"), "useful": topic[0]}
        slides = slides_for("useful", useful=topic)
        text = caption("useful", None, ref, topic, now.date())
        score = 0
    else:
        f = facts(ps, day, live=not morning)
        look = pick_look(f, now.date(), now.weekday())
        slides = slides_for(look, f)
        text = caption(look, f, ref)
        D = ps.card_data(day.isoformat() if morning else None)
        score = f["score"]
        topic = None
    D.update(ref=ref, look=look, slot="am" if morning else "pm", hook=text.split("\n")[0])
    mp4, said = None, None
    try:
        import voice as vo
        said = vo.say(narration(look, f, topic), os.path.join(ps.OUT_DIR, "daily_voice.mp3"))
        if said:   # ElevenLabs' free plan asks for a credit
            text = text.replace("\n\n" + ALERTS, "\n" + vo.CREDIT + "\n\n" + ALERTS)
    except Exception as exc:
        print("Voice skipped:", exc)
    for attempt in ([said, None] if said else [None]):
        try:
            mp4 = render(look, slides, f, ref, reel, cover, attempt)
        except Exception as exc:
            print("Simple reel not made:", exc)
            mp4 = None
        if mp4:
            said = attempt
            break
    if said is None and vo_credit_in(text):
        text = text.replace("\n" + vo.CREDIT, "")
    D["voice"] = bool(said)
    if os.path.exists(cover):
        import shutil
        shutil.copyfile(cover, img)
    fb_text = ps.with_hashtags(text, kind, score, ref)
    return {"kind": kind, "img": img, "ref": ref, "text": fb_text, "ig_text": fb_text, "reel": mp4,
            "hook_type": look, "cover": cover if os.path.exists(cover) else None, "figs": D}
