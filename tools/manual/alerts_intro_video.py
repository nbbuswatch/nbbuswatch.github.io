#!/usr/bin/env python3
"""Cancellation alerts intro video (18 Dec 2026): 27 s, 9:16, standard Opal blue ticket look, soft music.

  python3 tools/manual/alerts_intro_video.py <out.mp4> <cover.png> <REF> "<DAY & TIME text>" [music.m4a]

Run from the repo root. No bus figures in it: it only shows how the Alerts tab works on a phone
(open the tab, add your bus, turn alerts on, the cancelled / back on notifications).
The notifications on screen are labelled as an example. Owner's rules: plain words, no school runs,
never a driver or a real run.  PREVIEW="2,8,13,17,21,25" saves PNG frames to /tmp and stops.
"""
import math, os, random, subprocess, sys, tempfile
sys.path.insert(0, "tools")
from card_styles import F, fit, mix, card, bus, _ffmpeg, TICKET, NAVY, GREY, FOOT, SITE, RATINGS
from PIL import Image, ImageDraw

OUT, COVER, REF, WHEN = sys.argv[1:5]
MUSIC = sys.argv[5] if len(sys.argv) > 5 else None
FPS, SECS = 30, 27.0
N = int(FPS * SECS)
W, H = 1080, 1920
t = TICKET[0]
GREEN, RED = "#008a17", "#d93636"
ACC = "#1a5fb4"
x0, y0, x1, y1 = 70, 60, 1010, 1690

# example bus (a real timetabled trip, shown only as an example)
EX_TIME, EX_ROUTE, EX_TO, EX_FROM = "7:16am", "199", "Manly", "Barrenjoey Rd opp Village Park"

# step captions (start second, text)
STEPS = [(0.0, "1", "Open the Alerts tab"),
         (5.5, "2", "Add the bus you catch"),
         (11.5, "3", "Tap Turn on alerts"),
         (15.0, "4", "Bus cancelled? Your phone tells you"),
         (19.5, "5", "Put back on? You hear that too")]
CTA_AT = 22.5
HOOKS = [(0.0, 2.0, "Bus cancelled and nobody told you?"), (2.0, 4.0, "NEW: free cancellation alerts")]

# ---- helpers --------------------------------------------------------------------------------------------
def fade(im, e):
    if e >= 1:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0, e))))
    return im


def ease(a):
    a = max(0.0, min(1.0, a))
    return 1 - (1 - a) ** 3


def wrap(d, text, font, maxw):
    out, line = [], ""
    for w in text.split():
        tryl = (line + " " + w).strip()
        if d.textlength(tryl, font=font) <= maxw:
            line = tryl
        else:
            out.append(line)
            line = w
    if line:
        out.append(line)
    return out


def bell(d, cx, cy, s, col):
    d.pieslice((cx - s * .6, cy - s * .75, cx + s * .6, cy + s * .55), 180, 360, fill=col)
    d.rectangle((cx - s * .6, cy - s * .12, cx + s * .6, cy + s * .35), fill=col)
    d.polygon([(cx - s * .6, cy + s * .3), (cx - s * .8, cy + s * .5), (cx + s * .8, cy + s * .5), (cx + s * .6, cy + s * .3)], fill=col)
    d.ellipse((cx - s * .18, cy + s * .5, cx + s * .18, cy + s * .8), fill=col)


def banner(text, sub=None, col=GREEN):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bx0, by0, bx1, by1 = x0 + 20, y0 + 135, x1 - 20, y0 + 295
    d.rounded_rectangle((bx0, by0, bx1, by1), 26, fill=NAVY)
    d.rounded_rectangle((bx0, by0, bx0 + 26, by1), 13, fill=col)
    d.rectangle((bx0 + 13, by0, bx0 + 26, by1), fill=col)
    cx = (bx0 + 26 + bx1) / 2
    if sub:
        d.text((cx, by0 + 55), text, font=fit(d, text, "Black", 58, bx1 - bx0 - 90), fill="white", anchor="mm")
        d.text((cx, by0 + 115), sub, font=fit(d, sub, "Bold", 36, bx1 - bx0 - 90), fill="#bcd3f5", anchor="mm")
    else:
        d.text((cx, (by0 + by1) / 2), text, font=fit(d, text, "Black", 60, bx1 - bx0 - 90), fill="white", anchor="mm")
    return im


# ---- phone screen ---------------------------------------------------------------------------------------
PX0, PY0, PX1, PY1 = 210, 488, 870, 1548          # phone body on the frame
DW, DH = PX1 - PX0 - 32, PY1 - PY0 - 32           # screen size on the frame
ZOOM = 1.167                                      # screen is laid out smaller and scaled up, so its text reads on a phone
SW, SH = round(DW / ZOOM), round(DH / ZOOM)       # screen layout size
BG, CARDC, BORDER, INK, SUB = "#f6f6f4", "#ffffff", "#e2e2e2", "#191919", "#666666"
TABS = ["Home", "Next bus", "Near me", "School", "Alerts", "Report"]


def site_top(d, alerts_on):
    d.rectangle((0, 0, SW, SH), fill=BG)
    # status bar
    d.text((22, 20), "7:02", font=F(20, "Bold"), fill=INK, anchor="lm")
    d.rounded_rectangle((SW - 58, 12, SW - 24, 28), 4, outline=INK, width=2)
    d.rectangle((SW - 54, 16, SW - 34, 24), fill=INK)
    # title
    d.rounded_rectangle((18, 52, 54, 88), 8, fill=ACC)
    bus(d, 22, 60, 14, "white", ACC, "white", None)
    d.text((66, 70), "Northern Beaches Bus Watch", font=F(23, "Black"), fill=INK, anchor="lm")
    d.text((18, 108), "Independent tracking of cancelled and late local buses.", font=F(14, "Medium"), fill=SUB, anchor="lm")
    # tab bar
    ty0, ty1 = 132, 204
    d.rectangle((0, ty0, SW, ty1), fill=CARDC)
    d.rectangle((0, ty1 - 4, SW, ty1), fill=RED)
    tw = SW / len(TABS)
    for k, name in enumerate(TABS):
        cx = tw * k + tw / 2
        sel = (name == "Alerts" and alerts_on) or (name == "Home" and not alerts_on)
        if sel:
            d.rounded_rectangle((cx - tw / 2 + 4, ty0 + 6, cx + tw / 2 - 4, ty1 - 10), 12, fill="#e6eefb")
        if name == "Alerts":
            bell(d, cx, ty0 + 26, 13, ACC if sel else INK)
        else:
            d.ellipse((cx - 9, ty0 + 17, cx + 9, ty0 + 35), outline=ACC if sel else INK, width=3)
        d.text((cx, ty0 + 52), name, font=fit(d, name, "Bold", 15, tw - 6), fill=ACC if sel else INK, anchor="mm")
    return tw


def skeleton(d):
    y = 222
    for h in (150, 230, 190, 160):
        d.rounded_rectangle((16, y, SW - 16, y + h), 14, fill=CARDC, outline=BORDER, width=2)
        d.rounded_rectangle((34, y + 22, 34 + SW * .45, y + 40), 8, fill="#e9e9e6")
        for r in range(1, h // 46):
            d.rounded_rectangle((34, y + 22 + r * 38, SW - 34 - (r * 37) % 120, y + 36 + r * 38), 7, fill="#f0f0ed")
        y += h + 16


def select(d, y, label, value, shown):
    d.text((34, y), label, font=F(14, "Bold"), fill=SUB, anchor="lm")
    d.rounded_rectangle((34, y + 16, SW - 34, y + 60), 22, fill=CARDC, outline=ACC if shown else BORDER, width=2)
    txt = value if shown else "Pick…"
    d.text((54, y + 38), txt, font=fit(d, txt, "SemiBold", 19, SW - 130), fill=INK if shown else SUB, anchor="lm")
    d.polygon([(SW - 66, y + 33), (SW - 52, y + 33), (SW - 59, y + 43)], fill=SUB)


def button(d, cx, y, text, dark=True, w=None, icon=False, scale=1.0):
    f = F(19, "Bold")
    tw = d.textlength(text, font=f) + (30 if icon else 0)
    bw = (w or tw + 48) * scale
    bh = 46 * scale
    d.rounded_rectangle((cx - bw / 2, y - bh / 2, cx + bw / 2, y + bh / 2), bh / 2,
                        fill=INK if dark else CARDC, outline=INK if dark else BORDER, width=2)
    tx = cx + (15 if icon else 0)
    if icon:
        bell(d, cx - tw / 2 + 12, y - 3, 10, "white" if dark else INK)
    d.text((tx, y), text, font=f, fill="white" if dark else INK, anchor="mm")


def alerts_card(d, T):
    """Alerts tab at time T (seconds)."""
    top = 220
    d.rounded_rectangle((14, top, SW - 14, SH - 16), 16, fill=CARDC, outline=BORDER, width=2)
    d.text((34, top + 36), "Cancellation alerts", font=F(27, "Black"), fill=INK, anchor="lm")
    y = top + 66
    for ln in wrap(d, "Get a notification on this phone when your bus is cancelled, and again if it's put back on. No app, no sign-up.",
                   F(16, "Medium"), SW - 76):
        d.text((34, y), ln, font=F(16, "Medium"), fill=SUB, anchor="lm")
        y += 22
    y += 18
    d.text((34, y), "1. Your buses", font=F(20, "Black"), fill=INK, anchor="lm")
    y += 34
    added = T >= 10.0
    if not added:
        d.text((34, y), "ADD A BUS", font=F(14, "Bold"), fill=SUB, anchor="lm")
        d.text((SW - 34, y), "Cancel", font=F(15, "Bold"), fill=ACC, anchor="rm")
        y += 22
        select(d, y, "ROUTE", EX_ROUTE, T >= 6.3)
        select(d, y + 74, "DIRECTION", "To " + EX_TO, T >= 7.1)
        select(d, y + 148, "WHICH BUS?", f"{EX_TIME} from Barrenjoey Rd", T >= 7.9)
        yy = y + 232
        d.text((34, yy), "WHICH DAYS?", font=F(14, "Bold"), fill=SUB, anchor="lm")
        dw = (SW - 68 - 6 * 6) / 7
        for k, n in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
            on = T >= 8.7 and k < 5
            bx = 34 + k * (dw + 6)
            d.rounded_rectangle((bx, yy + 18, bx + dw, yy + 56), 19, fill=ACC if on else CARDC, outline=ACC if on else BORDER, width=2)
            d.text((bx + dw / 2, yy + 37), n, font=F(14, "Bold"), fill="white" if on else INK, anchor="mm")
        by = yy + 100
        ready = T >= 7.9
        sc = 1.0
        if 9.5 <= T < 9.8:
            sc = .94
        if ready:
            button(d, SW / 2, by, "＋ Add this bus".replace("＋", "+"), True, SW - 68, scale=sc)
        else:
            d.rounded_rectangle((34, by - 23, SW - 34, by + 23), 23, fill="#cfcfcc")
            d.text((SW / 2, by), "+ Add this bus", font=F(19, "Bold"), fill="white", anchor="mm")
        return (SW / 2, by) if 9.2 <= T < 10.0 else None
    # bus row (slides in)
    e = ease((T - 10.0) / .35)
    rx = 34 - (1 - e) * 60
    d.rounded_rectangle((rx - 6, y - 8, SW - 34, y + 64), 12, fill=mix(CARDC, "#2e9e3e", .10 * (1 - ease((T - 10.6) / .8))))
    d.text((rx + 4, y + 18), EX_TIME, font=F(22, "Black"), fill=INK, anchor="lm")
    bx = rx + 112
    d.rounded_rectangle((bx, y + 4, bx + 52, y + 34), 8, fill=ACC)
    d.text((bx + 26, y + 19), EX_ROUTE, font=F(17, "Black"), fill="white", anchor="mm")
    d.text((bx + 62, y + 19), "To " + EX_TO, font=F(19, "Bold"), fill=INK, anchor="lm")
    d.text((bx, y + 50), "Weekdays", font=F(15, "Medium"), fill=SUB, anchor="lm")
    d.text((SW - 52, y + 22), "×", font=F(28, "Bold"), fill=SUB, anchor="mm")
    y += 92
    button(d, 34 + 75, y, "+ Add a bus", False, 150)
    y += 48
    d.line((34, y, SW - 34, y), fill=BORDER, width=2)
    y += 34
    d.text((34, y), "2. Turn on alerts", font=F(20, "Black"), fill=INK, anchor="lm")
    y += 50
    on = T >= 13.0
    tap = None
    if not on:
        sc = .94 if 12.6 <= T < 12.9 else 1.0
        button(d, 34 + 115, y, "Turn on alerts", True, 230, icon=True, scale=sc)
        tap = (34 + 115, y) if T >= 12.0 else None
    else:
        e2 = ease((T - 13.0) / .4)
        col = mix(CARDC, INK, e2)
        bell(d, 46, y - 3, 11, col)
        d.text((64, y), "Alerts are on", font=F(19, "Black"), fill=col, anchor="lm")
        d.text((64 + d.textlength("Alerts are on ", font=F(19, "Black")), y), "for 1 bus on this phone.",
               font=F(19, "Medium"), fill=mix(CARDC, INK, e2), anchor="lm")
        y += 52
        button(d, 34 + 70, y, "Send a test", False, 140)
        button(d, 34 + 140 + 14 + 60, y, "Turn off", False, 120)
    y += 64
    d.line((34, y, SW - 34, y), fill=BORDER, width=2)
    y += 34
    d.text((34, y), "Recent alerts", font=F(20, "Black"), fill=INK, anchor="lm")
    y += 30
    f = F(16, "Medium")
    words = [("Cancellations show here in ", SUB), ("red", RED), (" and buses put back on in ", SUB), ("green", GREEN), (".", SUB)]
    xx, yy = 34, y
    sp = d.textlength(" ", font=f)
    for txt, c in words:
        for w in txt.split():
            ff = F(16, "Bold") if c != SUB else f
            wl = d.textlength(w, font=ff)
            if w != "." and xx > 34:
                xx += sp
            if xx + wl > SW - 34:
                xx, yy = 34, yy + 22
            d.text((xx, yy), w, font=ff, fill=c, anchor="lm")
            xx += wl
    return tap


def notif(kind):
    nw, nh = SW - 28, 188
    im = Image.new("RGBA", (nw, nh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, nw - 1, nh - 1), 26, fill=(250, 250, 250, 240))
    d.rounded_rectangle((18, 18, 50, 50), 8, fill=ACC)
    bus(d, 21, 25, 12, "white", ACC, "white", None)
    d.text((62, 34), "BUS WATCH", font=F(15, "Bold"), fill=SUB, anchor="lm")
    d.text((nw - 20, 34), "now", font=F(15, "Medium"), fill=SUB, anchor="rm")
    col = RED if kind == "cx" else GREEN
    word = "CANCELLED:" if kind == "cx" else "BACK ON:"
    d.ellipse((20, 66, 40, 86), fill=col)
    d.text((50, 76), word, font=F(20, "Black"), fill=col, anchor="lm")
    wx = 50 + d.textlength(word + " ", font=F(20, "Black"))
    rest = f"{EX_TIME} {EX_ROUTE} to {EX_TO}"
    d.text((wx, 76), rest, font=fit(d, rest, "Black", 20, nw - wx - 16), fill=INK, anchor="lm")
    body = (f"Your {EX_TIME} {EX_ROUTE} from {EX_FROM} won't run today. Tap to see the next bus." if kind == "cx"
            else f"Good news. Your {EX_TIME} {EX_ROUTE} from {EX_FROM} has been put back on and should run as timetabled.")
    y = 110
    for ln in wrap(d, body, F(17, "Medium"), nw - 40)[:3]:
        d.text((20, y), ln, font=F(17, "Medium"), fill=INK, anchor="lm")
        y += 25
    return im


NOTIF = {"cx": notif("cx"), "back": notif("back")}


def lock_screen(T):
    im = Image.new("RGBA", (SW, SH), (0, 0, 0, 255))
    d = ImageDraw.Draw(im)
    for yy in range(SH):
        a = yy / SH
        d.line((0, yy, SW, yy), fill=mix(mix("#0f2747", "#1a5fb4", .6), "#2e8fa6", a))
    d.text((SW / 2, 120), "Friday 18 December", font=F(22, "SemiBold"), fill="white", anchor="mm")
    d.text((SW / 2, 205), "7:02", font=F(110, "Bold"), fill="white", anchor="mm")
    top = 300
    slots = []
    if T >= 15.6:
        slots.append(("cx", 15.6))
    if T >= 19.8:
        slots.insert(0, ("back", 19.8))
    y = top
    for k, (kind, at) in enumerate(slots):
        n = NOTIF[kind]
        e = ease((T - at) / .45)
        yy = y - (1 - e) * 160
        if kind == "cx" and len(slots) == 2:            # pushed down when the green one lands
            yy = top + (n.height + 14) * ease((T - 19.8) / .45)
        im.alpha_composite(fade(n, e), (14, int(yy)))
        y += n.height + 14
    if slots:
        d.text((SW / 2, SH - 70), "Example alerts", font=F(18, "SemiBold"), fill=(255, 255, 255, 200), anchor="mm")
    return im


def screen(T):
    if T >= 15.0:
        return lock_screen(T), None
    im = Image.new("RGBA", (SW, SH), BG)
    d = ImageDraw.Draw(im)
    alerts_on = T >= 4.3
    tw = site_top(d, alerts_on)
    tap = None
    if not alerts_on:
        skeleton(d)
        if T >= 3.2:
            tap = (tw * 4 + tw / 2, 160)
    else:
        if T < 5.5:
            alerts_card(d, 5.5)     # empty-form state before step 2 starts filling
        else:
            tap = alerts_card(d, T)
    return im, tap


# ---- static base ----------------------------------------------------------------------------------------
base = Image.new("RGBA", (W, H), t["bg"])
bd = ImageDraw.Draw(base)
for y in range(0, W + H, 60):
    bd.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
card(base, (x0, y0, x1, y1), 36, t["paper"], 22, 10, 60)
bd = ImageDraw.Draw(base)
bd.rounded_rectangle((x0, y0, x1, y0 + 120), 36, fill=t["acc"])
bd.rectangle((x0, y0 + 60, x1, y0 + 120), fill=t["acc"])
bus(bd, x0 + 45, y0 + 38, 30, "white", t["acc"], "white", None)
pf = F(24, "Black")
pill = "NEW"
pw = bd.textlength(pill, font=pf) + 36
bd.rounded_rectangle((x1 - 40 - pw, y0 + 38, x1 - 40, y0 + 82), 22, fill="white")
bd.text((x1 - 40 - pw / 2, y0 + 60), pill, font=pf, fill=t["acc"], anchor="mm")
bd.text((x0 + 130, y0 + 60), "NORTHERN BEACHES BUSES",
        font=fit(bd, "NORTHERN BEACHES BUSES", "Black", 38, x1 - 40 - x0 - 130 - pw - 20), fill="white", anchor="lm")
title, sub = "Bus Watch cancellation alerts", "Free · no app to download · no sign-up"
bd.text((540, y0 + 190), title, font=fit(bd, title, "Black", 62, 860), fill=NAVY, anchor="mm")
bd.text((540, y0 + 255), sub, font=fit(bd, sub, "SemiBold", 32, 860), fill=GREY, anchor="mm")
line = lambda yy, a=.15: bd.line((x0 + 55, yy, x1 - 55, yy), fill=mix(t["paper"], NAVY, a), width=3)
line(y0 + 295)
# phone body
card(base, (PX0, PY0, PX1, PY1), 58, "#1b1f24", 18, 8, 70)
bd = ImageDraw.Draw(base)
yb = y1 - 80
line(yb)
bd.text((x0 + 55, yb + 40), "REF", font=F(28, "Bold"), fill=t["muted"], anchor="lm")
bd.text((x1 - 55, yb + 40), REF, font=F(36, "Black"), fill=t["muted"], anchor="rm")
bd.text((540, 1852), "Tap the Alerts tab · Follow for daily bus updates", font=F(30, "Bold"), fill=NAVY, anchor="mm")
bd.text((540, 1895), FOOT, font=fit(bd, FOOT, "SemiBold", 22, 1000), fill=t["foot"], anchor="mm")

MASK = Image.new("L", (DW, DH), 0)
ImageDraw.Draw(MASK).rounded_rectangle((0, 0, DW - 1, DH - 1), 46, fill=255)
hooks = [(a, b, banner(txt)) for a, b, txt in HOOKS]
cta = banner("Free at " + SITE, "Tap the Alerts tab", t["acc"])


def caption(fr, T):
    k = max(i for i, s in enumerate(STEPS) if T >= s[0])
    at, num, txt = STEPS[k]
    d = ImageDraw.Draw(fr)
    cy = 425
    e = ease((T - at) / .3) if k else 1.0
    if T >= CTA_AT:      # facts in place of the step line
        e = ease((T - CTA_AT) / .3)
        a = "Android: open it in Chrome"
        b = "iPhone: add it to your Home Screen first (iOS 16.4+)"
        d.text((540, cy - 20), a, font=F(30, "ExtraBold"), fill=mix(t["paper"], NAVY, e), anchor="mm")
        d.text((540, cy + 22), b, font=fit(d, b, "Bold", 28, 860), fill=mix(t["paper"], GREY, e), anchor="mm")
        return
    off = (1 - e) * 30
    r = 32
    d.ellipse((x0 + 60, cy - r + off, x0 + 60 + 2 * r, cy + r + off), fill=mix(t["paper"], t["acc"], e))
    d.text((x0 + 60 + r, cy + off), num, font=F(36, "Black"), fill=mix(t["paper"], "#ffffff", e), anchor="mm")
    d.text((x0 + 60 + 2 * r + 22, cy + off), txt, font=fit(d, txt, "Black", 44, x1 - x0 - 200),
           fill=mix(t["paper"], NAVY, e), anchor="lm")


def frame(i):
    T = i / FPS
    fr = base.copy()
    scr, tap = screen(T)
    fr.paste(scr.resize((DW, DH), Image.LANCZOS), (PX0 + 16, PY0 + 16), MASK)
    d = ImageDraw.Draw(fr)
    if tap:          # finger tap: ring that shrinks onto the target then pops
        cx, cy = PX0 + 16 + tap[0] * ZOOM, PY0 + 16 + tap[1] * ZOOM
        ph = (T * 1.6) % 1.0
        rr = 46 - 22 * ease(ph * 1.5)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(26, 95, 180, int(90 * (1 - ph))), outline=(255, 255, 255, 220), width=4)
        fr.alpha_composite(lay)
    caption(fr, T)
    # stat strip under the phone: data used
    if T >= CTA_AT:
        e = ease((T - CTA_AT - .2) / .3)
        txt = "Each alert uses about 1 to 2 KB of data"
        d.text((540, 1580), txt, font=F(28, "Bold"), fill=mix(t["paper"], NAVY, e), anchor="mm")
    for a, b, hb in hooks:
        if a <= T < b:
            e = min(1.0, (T - a) / .25) if a > 0 else 1.0
            e = min(e, (b - T) / .25)
            fr.alpha_composite(fade(hb, e), (0, 0))
    if T >= CTA_AT:
        fr.alpha_composite(fade(cta, (T - CTA_AT) / .3), (0, 0))
    # bottom pill, pulses during the call to action
    s = 1.0
    if T >= CTA_AT:
        s = 1 + .035 * math.sin((T - CTA_AT) * 2 * math.pi * 1.2)
    d = ImageDraw.Draw(fr)
    pw2, ph2 = 780 * s, 85 * s
    d.rounded_rectangle((540 - pw2 / 2, 1772 - ph2 / 2, 540 + pw2 / 2, 1772 + ph2 / 2), 43, fill=t["acc"])
    txt = "Free alerts: " + SITE
    d.text((540, 1772), txt, font=fit(d, txt, "ExtraBold", int(38 * s), int(740 * s)), fill="white", anchor="mm")
    return fr


if os.environ.get("PREVIEW"):
    for sec in os.environ["PREVIEW"].split(","):
        frame(int(float(sec) * FPS)).convert("RGB").save(f"/tmp/al_{sec}.png")
    sys.exit()
exe = _ffmpeg()
if MUSIC is None:
    pack = sorted(f for f in os.listdir("assets/music") if f.endswith(".m4a"))
    MUSIC = os.path.join("assets/music", random.Random(REF).choice(pack))
with tempfile.TemporaryDirectory() as tmp:
    for i in range(N):
        im = frame(i).convert("RGB")
        im.save(os.path.join(tmp, f"f{i:04d}.png"), compress_level=1)
        if i == int(FPS * 21.5):
            im.save(COVER, "PNG", optimize=True)   # cover: both example alerts on the lock screen
    cmd = [exe, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "f%04d.png"),
           "-stream_loop", "-1", "-i", MUSIC,
           "-af", f"afade=t=in:st=0:d=0.4,afade=t=out:st={SECS - 1.5:.1f}:d=1.5",
           "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
           "-c:a", "aac", "-b:a", "128k", "-t", f"{SECS}", "-movflags", "+faststart", OUT]
    subprocess.run(cmd, check=True)
print("made", OUT, "music", os.path.basename(MUSIC))
