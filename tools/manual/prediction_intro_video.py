#!/usr/bin/env python3
"""Prediction League intro video (14 Dec 2026): 20 s, 9:16, standard Opal blue ticket look, soft music.

  python3 tools/manual/prediction_intro_video.py <out.mp4> <cover.png> <REF> "<DAY & TIME text>" [music.m4a]

Run from the repo root. No bus data in it: it only explains the game (what it is, how to play, free, where).
Never use betting words on it (odds, bet, wager, punt) and promise no prizes.
"""
import math, os, random, subprocess, sys, tempfile
sys.path.insert(0, "tools")
from card_styles import (F, fit, mix, card, bus, surfer_face, _flap, _ffmpeg, TICKET, NAVY, GREY, FOOT, SITE,
                         RATINGS, FACE_SZ)
from PIL import Image, ImageDraw

OUT, COVER, REF, WHEN = sys.argv[1:5]
MUSIC = sys.argv[5] if len(sys.argv) > 5 else None
FPS, SECS = 30, 20.0
N = int(FPS * SECS)
W, H = 1080, 1920
t = TICKET[0]                       # Opal blue = hand-made posts
GREEN = RATINGS[0][1]
x0, y0, x1, y1 = 70, 60, 1010, 1690

ROWS = [
    ("1  PICK A NICKNAME", "No email or real name needed"),
    ("2  MAKE A PREDICTION", "How many local buses get cancelled?"),
    ("3  PICK HOW YOU PLAY", "Whole network · your route · head to head"),
    ("4  CLIMB THE LEADERBOARDS", "Today · this week · this month · all time"),
    ("5  COME BACK EACH DAY", "+100 free Wheel Nuts every visit"),
]
HOOKS = ["Think you know your buses?", "NEW: Bus Watch Prediction League"]


def nut(d, cx, cy, r, col, hole):
    """Hex nut (the site's Wheel Nuts icon)."""
    pts = [(cx + r * math.cos(math.pi / 6 + k * math.pi / 3), cy + r * math.sin(math.pi / 6 + k * math.pi / 3)) for k in range(6)]
    d.polygon(pts, fill=col)
    d.ellipse((cx - r * .42, cy - r * .42, cx + r * .42, cy + r * .42), fill=hole)


def banner(text, sub=None, col=GREEN):
    """Navy banner over the title area (same look as the daily hook banner)."""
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
        d.text((cx, (by0 + by1) / 2), text, font=fit(d, text, "Black", 62, bx1 - bx0 - 90), fill="white", anchor="mm")
    return im


def fade(im, e):
    if e >= 1:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0, e))))
    return im


# ---- static base -------------------------------------------------------------------------------------------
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
title, sub = "Bus Watch Prediction League", "A free, just-for-fun points game · in beta"
bd.text((540, y0 + 190), title, font=fit(bd, title, "Black", 62, 860), fill=NAVY, anchor="mm")
bd.text((540, y0 + 255), sub, font=fit(bd, sub, "SemiBold", 32, 860), fill=GREY, anchor="mm")
line = lambda yy, a=.15: bd.line((x0 + 55, yy, x1 - 55, yy), fill=mix(t["paper"], NAVY, a), width=3)
line(y0 + 295)
yd = y0 + 345
bd.text((x0 + 55, yd), "DAY & TIME", font=F(28, "Bold"), fill=t["muted"], anchor="lm")
bd.text((x1 - 55, yd), WHEN, font=fit(bd, WHEN, "ExtraBold", 40, 600), fill=NAVY, anchor="rm")
line(yd + 45, .08)
yb = y1 - 80
line(yb)
bd.text((x0 + 55, yb + 40), "REF", font=F(28, "Bold"), fill=t["muted"], anchor="lm")
bd.text((x1 - 55, yb + 40), REF, font=F(36, "Black"), fill=t["muted"], anchor="rm")
fine = "Wheel Nuts are free points: no real money, can't be bought, no prizes."
bd.text((540, yb - 24), fine, font=fit(bd, fine, "SemiBold", 24, 860), fill=t["muted"], anchor="mm")
bd.text((540, 1852), "Tap the Predictions tab · Follow for daily bus updates", font=F(30, "Bold"), fill=NAVY, anchor="mm")
bd.text((540, 1895), FOOT, font=fit(bd, FOOT, "SemiBold", 22, 1000), fill=t["foot"], anchor="mm")
line(990)

face = surfer_face(0, FACE_SZ)          # happy face (Santa hat in December, as on the auto posts)
hooks = [banner(HOOKS[0]), banner(HOOKS[1])]
cta = banner("Play free at " + SITE, "Tap the Predictions tab", t["acc"])

# ---- timing (frames) ----------------------------------------------------------------------------------------
count_f = int(FPS * 1.0)                 # 0 -> 1,000 in ~1 s (the fast count-up that drew the views)
row_start, flip_f, row_gap = int(FPS * 0.9), int(FPS * 0.6), int(FPS * 0.35)
stamp_at = int(FPS * 3.2)                # FREE TO PLAY stamp lands
hook1_end, hook2_end, hook_fade = int(FPS * 1.6), int(FPS * 3.4), int(FPS * 0.3)
walk_from, walk_each = int(FPS * 4.0), int(FPS * 2.4)   # highlight walks through the 5 steps, 4 s to 16 s
cta_at = int(FPS * 16.2)

top_rows, step = 1055, 98


def stamp_img():
    s = Image.new("RGBA", (420, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    d.rounded_rectangle((8, 8, 412, 192), 24, outline=GREEN, width=10)  # rubber stamp
    d.text((210, 78), "FREE TO PLAY", font=F(56, "Black"), fill=GREEN, anchor="mm")
    d.text((210, 142), "NO REAL MONEY", font=F(34, "ExtraBold"), fill=GREEN, anchor="mm")
    return s.rotate(5, resample=Image.BICUBIC, expand=True)


STAMP = stamp_img()


def frame(i):
    fr = base.copy()
    dr = ImageDraw.Draw(fr)
    # count block
    a = min(1.0, i / count_f)
    ease = 1 - (1 - a) ** 3
    dr.text((540, 480), "EVERY NEW PLAYER STARTS WITH", font=F(32, "Bold"), fill=t["muted"], anchor="mm")
    num = f"{round(1000 * ease):,}"
    fb = F(190, "Black")
    wn = dr.textlength(num, font=fb)
    nr = 62
    gx = 540 - (FACE_SZ + 30) / 2
    xs = gx - (wn + nr * 2 + 24) / 2
    nut(dr, xs + nr, 610, nr, "#c28a12", t["paper"])
    dr.text((xs + nr * 2 + 24, 610), num, font=fb, fill=t["acc"] if a < 1 else GREEN, anchor="lm")
    fx = int(xs + nr * 2 + 24 + wn + 30)
    fr.paste(face, (fx, int(610 - FACE_SZ / 2)), face)
    if a >= 1:
        dr.text((540, 745), "free Wheel Nuts to play with", font=F(48, "ExtraBold"), fill=NAVY, anchor="mm")
    # how-to rows (split-flap in)
    hl = None
    if i >= walk_from and i < cta_at:
        hl = min(len(ROWS) - 1, (i - walk_from) // walk_each)
    dr.text((x0 + 55, top_rows - 45), "HOW TO PLAY", font=F(28, "Black"), fill=t["acc"], anchor="lm")
    for k, (lab, val) in enumerate(ROWS):
        p = (i - row_start - k * row_gap) / flip_f
        if p <= 0:
            break
        p = min(1.0, p)
        y = top_rows + k * step
        if hl == k:
            kk = (i - walk_from - k * walk_each) / (FPS * .25)
            e = min(1.0, kk)
            dr.rounded_rectangle((x0 + 30, y - 12, x1 - 30, y + step - 10), 20,
                                 fill=mix(t["paper"], t["acc"], .12 * e))
            dr.rounded_rectangle((x0 + 30, y - 12, x0 + 40, y + step - 10), 5, fill=t["acc"])
        v = _flap(val, p, i, k) if p < 1 else val
        layer = Image.new("RGBA", (W, 120), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.text((x0 + 60, 4), lab, font=F(27, "Black" if hl == k else "Bold"), fill=t["acc"] if hl == k else t["muted"])
        ld.text((x0 + 60, 40), v, font=fit(ld, v, "ExtraBold", 44, x1 - x0 - 120), fill=NAVY)
        fr.alpha_composite(fade(layer, min(1.0, p * 4)), (0, y - 4))
    # FREE TO PLAY stamp: slams in, settles
    if i >= stamp_at:
        q = min(1.0, (i - stamp_at) / (FPS * .25))
        sc = 1.8 - .8 * (1 - (1 - q) ** 3)
        st = STAMP.resize((int(STAMP.width * sc), int(STAMP.height * sc)), Image.BICUBIC)
        st = fade(st, q)
        cx, cy = 540, 872
        fr.alpha_composite(st, (int(cx - st.width / 2), int(cy - st.height / 2)))
    # banners over the title: two hooks, then the closing call to action
    if i < hook2_end:
        hb = hooks[0] if i < hook1_end else hooks[1]
        end = hook1_end if i < hook1_end else hook2_end
        e = 1.0 if i < end - hook_fade else (end - i) / hook_fade
        if i >= hook1_end and i < hook1_end + hook_fade:
            e = (i - hook1_end) / hook_fade
        fr.alpha_composite(fade(hb, e), (0, 0))
    if i >= cta_at:
        fr.alpha_composite(fade(cta, (i - cta_at) / (FPS * .3)), (0, 0))
    # bottom pill, pulses gently during the call to action
    s = 1.0
    if i >= cta_at:
        s = 1 + .035 * math.sin((i - cta_at) / FPS * 2 * math.pi * 1.2)
    pw2, ph2 = 780 * s, 85 * s
    dr = ImageDraw.Draw(fr)
    dr.rounded_rectangle((540 - pw2 / 2, 1772 - ph2 / 2, 540 + pw2 / 2, 1772 + ph2 / 2), 43, fill=t["acc"])
    txt = "Play free: " + SITE
    dr.text((540, 1772), txt, font=fit(dr, txt, "ExtraBold", int(38 * s), int(740 * s)), fill="white", anchor="mm")
    return fr


if os.environ.get("PREVIEW"):   # PREVIEW="0.5,2.5,6,12,18" saves those seconds as PNGs and stops
    for sec in os.environ["PREVIEW"].split(","):
        frame(int(float(sec) * FPS)).convert("RGB").save(f"/tmp/pv_{sec}.png")
    sys.exit()
exe = _ffmpeg()
if MUSIC is None:
    pack = sorted(f for f in os.listdir("assets/music") if f.endswith(".m4a"))
    MUSIC = os.path.join("assets/music", random.Random(REF).choice(pack))
with tempfile.TemporaryDirectory() as tmp:
    for i in range(N):
        im = frame(i).convert("RGB")
        im.save(os.path.join(tmp, f"f{i:04d}.png"), compress_level=1)
        if i == int(FPS * 12):
            im.save(COVER, "PNG", optimize=True)   # cover: everything shown, step 4 lit
    cmd = [exe, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "f%04d.png"),
           "-stream_loop", "-1", "-i", MUSIC,
           "-af", f"afade=t=in:st=0:d=0.4,afade=t=out:st={SECS - 1.5:.1f}:d=1.5",
           "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
           "-c:a", "aac", "-b:a", "128k", "-t", f"{SECS}", "-movflags", "+faststart", OUT]
    subprocess.run(cmd, check=True)
print("made", OUT, "music", os.path.basename(MUSIC))
