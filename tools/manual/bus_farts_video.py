#!/usr/bin/env python3
"""Bus Farts: the 9:16 video for Facebook and Instagram.

Run the scenes first (made-up physics from bus-farts/sim.js), then draw them:
  node tools/manual/bus_farts_dump.js bus-farts/sim.js /tmp/frames.jsonl
  python3 tools/manual/bus_farts_video.py <repo> /tmp/frames.jsonl <out.mp4> <ref> [music.m4a]

Just for fun. Made-up bus, made-up people, made-up air. No real route, bus or driver.
"""
import json, math, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

REPO, FRAMES, OUT, REF = sys.argv[1:5]
MUSIC = sys.argv[5] if len(sys.argv) > 5 else None
FPS, WID, HEI, SS = 30, 1080, 1920, 2          # drawn at 2x, then scaled down
BW, BL = 2.5, 12.5                            # bus, metres
S = 105                                       # pixels per metre (1x)
BUS_TOP = 492

NAVY, ROAD, FLOOR, AISLE = (11, 21, 48), (31, 36, 48), (45, 53, 80), (56, 66, 99)
WHITE, BODY, GREEN, MUTED = (255, 255, 255), (238, 242, 247), (155, 225, 93), (150, 165, 195)
SEAT, SEAT_BACK, RED, YELLOW = (53, 87, 168), (36, 60, 120), (229, 72, 61), (255, 205, 60)
SHIRTS = [(242, 140, 40), (70, 160, 210), (230, 230, 235), (60, 60, 70), (200, 70, 120), (110, 180, 120),
          (150, 110, 200), (240, 200, 70), (90, 120, 170), (190, 90, 60)]
SKINS = [(247, 214, 186), (233, 186, 150), (198, 144, 108), (150, 100, 70), (110, 72, 50)]
HAIRS = [(40, 30, 25), (90, 60, 35), (200, 160, 90), (25, 25, 25), (150, 150, 150), (120, 50, 30)]
POPS = ["PEW!", "OI!", "WHO?", "STREWTH", "FAIR GO!", "EWW", "MATE!", "OH NO"]


def font(name, size):
    return ImageFont.truetype(os.path.join(REPO, "fonts", name), size * SS)


ANTON = lambda s: font("Anton-Regular.ttf", s)
BOLD = lambda s: font("Inter-Bold.otf", s)
BLACK = lambda s: font("Inter-Black.otf", s)
SEMI = lambda s: font("Inter-SemiBold.otf", s)


def P(v):
    return int(round(v * SS))


def seats():
    out = []
    for y in (2.25, 3.05, 3.85, 4.65, 5.4):
        out += [(0.42, y), (0.88, y)]
    for y in (2.25, 3.05, 3.85, 4.65):
        out += [(1.62, y), (2.08, y)]
    y = 7.75
    while y < 11.7:
        out += [(0.42, y), (0.88, y), (1.62, y), (2.08, y)]
        y += 0.8
    out += [(0.42 + i * 0.415, 12.0) for i in range(5)]
    return out


def rr(d, box, r, **kw):
    d.rounded_rectangle([P(box[0]), P(box[1]), P(box[2]), P(box[3])], radius=P(r), **kw)


def text(d, xy, s, f, fill, anchor="la", stroke=0, sfill=NAVY):
    d.text((P(xy[0]), P(xy[1])), s, font=f, fill=fill, anchor=anchor, stroke_width=P(stroke), stroke_fill=sfill)


def draw_bus_static(d, bx):
    """Bus from above, roof off. bx = left edge in 1x pixels."""
    m = lambda x, y: (bx + x * S, BUS_TOP + y * S)
    # mirrors
    for x0 in (-0.22, BW + 0.02):
        x, y = m(x0, 0.35)
        rr(d, (x, y, x + 0.2 * S, y + 0.12 * S), 4, fill=(25, 28, 36))
    x0, y0 = m(0, 0); x1, y1 = m(BW, BL)
    rr(d, (x0, y0, x1, y1), 0.33 * S, fill=BODY, outline=(170, 180, 195), width=P(2))
    rr(d, (x0 + 0.1 * S, y0 + 0.1 * S, x1 - 0.1 * S, y1 - 0.1 * S), 0.25 * S, fill=FLOOR)
    # aisle
    a0, _ = m(1.05, 0); a1, _ = m(1.45, 0)
    d.rectangle([P(a0), P(y0 + 1.8 * S), P(a1), P(y0 + 11.75 * S)], fill=AISLE)
    # dash + windscreen
    d.rectangle([P(x0 + 0.12 * S), P(y0 + 0.12 * S), P(x1 - 0.12 * S), P(y0 + 0.36 * S)], fill=(20, 26, 40))
    # back bulkhead
    d.rectangle([P(x0 + 0.12 * S), P(y1 - 0.3 * S), P(x1 - 0.12 * S), P(y1 - 0.12 * S)], fill=(20, 26, 40))
    # wheelchair bay
    wx0, wy0 = m(1.55, 5.55); wx1, wy1 = m(2.36, 7.45)
    rr(d, (wx0, wy0, wx1, wy1), 6, outline=(90, 140, 220), width=P(2))
    # doors on the kerb side
    for a, b in ((0.45, 1.65), (5.85, 7.15)):
        dx, dy0 = m(0, a); _, dy1 = m(0, b)
        d.rectangle([P(dx - 2), P(dy0), P(dx + 0.1 * S + 1), P(dy1)], fill=(205, 212, 222))
        d.rectangle([P(dx - 2), P(dy0), P(dx + 0.1 * S + 1), P(dy0 + 4)], fill=YELLOW)
        d.rectangle([P(dx - 2), P(dy1 - 4), P(dx + 0.1 * S + 1), P(dy1)], fill=YELLOW)
        mid = (dy0 + dy1) / 2
        d.line([P(dx - 2), P(mid), P(dx + 0.1 * S), P(mid)], fill=(150, 158, 170), width=P(2))
    # seats (backrest at the back of each seat)
    for sx, sy in seats():
        cx, cy = m(sx, sy)
        rr(d, (cx - 0.2 * S, cy - 0.2 * S, cx + 0.2 * S, cy + 0.2 * S), 5, fill=SEAT)
        rr(d, (cx - 0.2 * S, cy + 0.1 * S, cx + 0.2 * S, cy + 0.22 * S), 4, fill=SEAT_BACK)
    # driver's seat + wheel
    cx, cy = m(2.0, 0.95)
    rr(d, (cx - 0.22 * S, cy - 0.2 * S, cx + 0.22 * S, cy + 0.25 * S), 6, fill=(60, 64, 76))
    d.ellipse([P(cx - 0.2 * S), P(cy - 0.52 * S), P(cx + 0.2 * S), P(cy - 0.36 * S)], outline=(15, 15, 20), width=P(5))
    # driver's cab screen
    d.line([P(x1 - 1.0 * S), P(y0 + 1.6 * S), P(x1 - 0.12 * S), P(y0 + 1.6 * S)], fill=(200, 210, 225), width=P(3))
    # grab poles
    for px, py in ((1.05, 2.0), (1.45, 4.25), (1.05, 5.7), (1.45, 7.4), (1.05, 9.35), (1.45, 11.0)):
        cx, cy = m(px, py)
        d.ellipse([P(cx - 4), P(cy - 4), P(cx + 4), P(cy + 4)], fill=YELLOW)


def draw_road(d, x0, x1, bx, t, kerb=True):
    d.rectangle([P(x0), P(BUS_TOP - 20), P(x1), P(BUS_TOP + BL * S + 20)], fill=ROAD)
    off = (t * 330) % 120
    if kerb:  # footpath on the left (we drive on the left)
        fx = bx - 0.95 * S
        d.rectangle([P(x0), P(BUS_TOP - 20), P(fx), P(BUS_TOP + BL * S + 20)], fill=(70, 76, 88))
        d.rectangle([P(fx - 6), P(BUS_TOP - 20), P(fx), P(BUS_TOP + BL * S + 20)], fill=(200, 204, 210))
        y = BUS_TOP - 20 - 120 + off
        while y < BUS_TOP + BL * S + 20:  # footpath joints
            d.line([P(x0), P(y), P(fx - 6), P(y)], fill=(60, 65, 76), width=P(2))
            y += 120
    lx = bx + BW * S + 0.7 * S
    y = BUS_TOP - 20 - 120 + off
    while y < BUS_TOP + BL * S + 20:
        y0, y1 = max(y, BUS_TOP - 20), min(y + 60, BUS_TOP + BL * S + 20)
        if y1 > y0:
            d.rectangle([P(lx - 4), P(y0), P(lx + 4), P(y1)], fill=(225, 225, 225))
        y += 120


def gauss_blur(a, sigma):
    r = int(3 * sigma)
    k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sigma * sigma)); k /= k.sum()
    a = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 1, a)


CELL = 0.05
GX, GY = int(BW / CELL), int(BL / CELL)


def cloud_layer(parts):
    g = np.zeros((GY, GX))
    if parts:
        p = np.array(parts)
        ix = np.clip((p[:, 0] / CELL).astype(int), 0, GX - 1)
        iy = np.clip((p[:, 1] / CELL).astype(int), 0, GY - 1)
        np.add.at(g, (iy, ix), p[:, 2])
    g = gauss_blur(g, 3.2)
    e = int(0.1 / CELL)                      # keep it inside the walls
    g[:e, :] = 0; g[-e:, :] = 0; g[:, :e] = 0; g[:, -e:] = 0
    return g


def paste_cloud(img, a, bx, strength=1.0):
    if a.max() < 0.002:
        return
    w, h = P(BW * S), P(BL * S)
    soft, deep = 1 - np.exp(-a / 0.07), 1 - np.exp(-a / 0.45)
    al = Image.fromarray((np.clip(soft * 190 * strength, 0, 255)).astype(np.uint8), "L").resize((w, h), Image.BILINEAR)
    core = Image.fromarray((np.clip(deep * 150 * strength, 0, 255)).astype(np.uint8), "L").resize((w, h), Image.BILINEAR)
    layer = Image.new("RGBA", (w, h), (150, 215, 70, 0)); layer.putalpha(al)
    dark = Image.new("RGBA", (w, h), (95, 140, 30, 0)); dark.putalpha(core)
    img.alpha_composite(layer, (P(bx), P(BUS_TOP)))
    img.alpha_composite(dark, (P(bx), P(BUS_TOP)))


def mix(c, d, k):
    return tuple(int(c[i] * (1 - k) + d[i] * k) for i in range(3))


def draw_person(d, cx, cy, look, smelled=False, shirt=None, scale=1.0):
    sh = shirt or SHIRTS[look % len(SHIRTS)]
    if smelled:
        sh = mix(sh, (130, 205, 60), 0.62)
    skin = SKINS[(look // 7) % len(SKINS)]; hair = HAIRS[(look // 37) % len(HAIRS)]
    w, h, hr = 0.23 * S * scale, 0.13 * S * scale, 0.105 * S * scale
    if smelled:
        d.ellipse([P(cx - w - 4), P(cy - h - 4), P(cx + w + 4), P(cy + h + 4)], outline=(170, 240, 90), width=P(3))
    d.ellipse([P(cx - w), P(cy - h), P(cx + w), P(cy + h)], fill=sh, outline=(20, 24, 34), width=P(1.5))
    d.ellipse([P(cx - hr), P(cy - hr - 3), P(cx + hr), P(cy + hr - 3)], fill=skin)
    d.ellipse([P(cx - hr), P(cy - hr + 1.5), P(cx + hr), P(cy + hr + 1.5)], fill=hair)


def draw_people(d, bx, st, farter_shirt=RED, walking=False, label="FARTER", label_side="left"):
    m = lambda x, y: (bx + x * S, BUS_TOP + y * S)
    for x, y, sm, pop, look in st["people"]:
        cx, cy = m(x, y)
        draw_person(d, cx, cy, look, bool(sm))
    dsm, dpop = st["driver"]
    cx, cy = m(2.0, 0.95)
    draw_person(d, cx, cy, 3, bool(dsm), shirt=(40, 70, 130))
    # farter
    fx, fy = m(1.25, st["fy"])
    draw_person(d, fx, fy, 11, False, shirt=farter_shirt, scale=1.08)
    # label
    f = ANTON(30)
    tw = f.getlength(label) / SS
    if label_side == "left":
        lx1 = bx - 16; lx0 = lx1 - tw - 26
        d.line([P(lx1), P(fy), P(fx - 0.25 * S), P(fy)], fill=YELLOW, width=P(3))
    else:
        lx0 = bx + BW * S + 16; lx1 = lx0 + tw + 26
        d.line([P(fx + 0.25 * S), P(fy), P(lx0), P(fy)], fill=YELLOW, width=P(3))
    rr(d, (lx0, fy - 22, lx1, fy + 22), 8, fill=YELLOW)
    text(d, ((lx0 + lx1) / 2, fy + 1), label, f, NAVY, anchor="mm")
    if walking:
        up = st.get("dir", -1) < 0
        ax = (lx0 + lx1) / 2; ay = fy - 40 if up else fy + 40
        tri = [(ax - 12, ay + (8 if up else -8)), (ax + 12, ay + (8 if up else -8)), (ax, ay + (-12 if up else 12))]
        d.polygon([(P(a), P(b)) for a, b in tri], fill=YELLOW)


def draw_pops(d, bx, st):
    f = ANTON(26)
    every = [(x, y, pop, look) for x, y, sm, pop, look in st["people"] if pop > 0.05]
    if st["driver"][1] > 0.05:
        every.append((2.0, 0.95, st["driver"][1], 5))
    for x, y, pop, look in every:
        cx, cy = bx + x * S, BUS_TOP + y * S - 0.32 * S - (1 - pop) * 18
        word = POPS[look % len(POPS)]
        a = int(255 * min(1, pop * 3))
        text(d, (cx, cy), word, f, (200, 255, 120, a), anchor="mm", stroke=3, sfill=(20, 30, 10, a))


def draw_streaks(d, bx, st):
    for x, y, u, v, age in st["flow"]:
        sp = math.hypot(u, v)
        if sp < 0.01:
            continue
        ln = min(0.4, 0.1 + sp * 1.6)
        a = int(42 * math.sin(math.pi * min(1, age / 4)))
        x0, y0 = bx + x * S, BUS_TOP + y * S
        d.line([P(x0 - u / sp * ln * S), P(y0 - v / sp * ln * S), P(x0), P(y0)], fill=(230, 240, 255, a), width=P(1.5))


def header(d, sub):
    d.rectangle([0, 0, P(WID), P(BUS_TOP - 20)], fill=NAVY)
    f = BOLD(26); s = "NORTHERN BEACHES BUS WATCH"; w = f.getlength(s) / SS
    rr(d, (WID / 2 - w / 2 - 22, 44, WID / 2 + w / 2 + 22, 92), 24, fill=(31, 95, 209))
    text(d, (WID / 2, 69), s, f, WHITE, anchor="mm")
    text(d, (WID / 2, 196), "BUS FARTS", ANTON(150), WHITE, anchor="mm", stroke=4, sfill=(60, 110, 20))
    text(d, (WID / 2, 298), sub, SEMI(34), MUTED, anchor="mm")


def counter(d, cx, y, title, n):
    text(d, (cx, y), title, ANTON(46), WHITE, anchor="mm")
    f1, f2 = ANTON(84), ANTON(36)
    s1 = str(n); w1 = f1.getlength(s1) / SS; w2 = f2.getlength("SMELLED IT") / SS
    x = cx - (w1 + 14 + w2) / 2
    text(d, (x, y + 104), s1, f1, GREEN, anchor="ls", stroke=3, sfill=(20, 40, 10))
    text(d, (x + w1 + 14, y + 104), "SMELLED IT", f2, WHITE, anchor="ls")


def footer(d):
    d.rectangle([0, P(BUS_TOP + BL * S + 20), P(WID), P(HEI)], fill=NAVY)
    text(d, (WID / 2, 1866), "Made-up bus, made-up people, made-up air. Just a bit of fun.", SEMI(24), MUTED, anchor="mm")
    text(d, (WID / 2, 1900), "nbbuswatch.github.io/bus-farts", BOLD(26), WHITE, anchor="mm")


def frame_scene1(fr):
    img = Image.new("RGBA", (P(WID), P(HEI)), NAVY + (255,))
    d = ImageDraw.Draw(img, "RGBA")
    cols = [(0, 540, 135 + 22, fr["a"], "UP THE FRONT", "left"), (540, 1080, 540 + 135 - 22, fr["b"], "DOWN THE BACK", "right")]
    for x0, x1, bx, st, title, side in cols:
        draw_road(d, x0, x1, bx, fr["t"], kerb=True)
        draw_bus_static(d, bx)
    for x0, x1, bx, st, title, side in cols:
        paste_cloud(img, cloud_layer(st["parts"]), bx)
    d = ImageDraw.Draw(img, "RGBA")
    for x0, x1, bx, st, title, side in cols:
        draw_streaks(d, bx, st)
        draw_people(d, bx, st, label_side=side)
        draw_pops(d, bx, st)
    d.rectangle([P(538), P(BUS_TOP - 20), P(542), P(BUS_TOP + BL * S + 20)], fill=NAVY)
    header(d, f"Same bus, same {fr['a']['onboard']} people. Windows shut, air-con on."); footer(d)
    for x0, x1, bx, st, title, side in cols:
        counter(d, (x0 + x1) / 2, 364, "FART " + title, st["noses"])
    return img


def frame_scene2(fr):
    img = Image.new("RGBA", (P(WID), P(HEI)), NAVY + (255,))
    d = ImageDraw.Draw(img, "RGBA")
    st = fr["a"]; bx = WID / 2 - BW * S / 2
    draw_road(d, 0, WID, bx, fr["t"], kerb=True)
    draw_bus_static(d, bx)
    paste_cloud(img, cloud_layer(st["parts"]), bx)
    d = ImageDraw.Draw(img, "RGBA")
    draw_streaks(d, bx, st)
    draw_people(d, bx, st, walking=st.get("walking"), label="CROP DUSTER", label_side="left")
    draw_pops(d, bx, st)
    header(d, "Now walk the aisle and let it leak."); footer(d)
    counter(d, WID / 2, 364, "THE CROP DUSTER", st["noses"])
    return img


def frame_end(res, k):
    img = Image.new("RGBA", (P(WID), P(HEI)), NAVY + (255,))
    d = ImageDraw.Draw(img, "RGBA")
    f = BOLD(26); s = "NORTHERN BEACHES BUS WATCH"; w = f.getlength(s) / SS
    rr(d, (WID / 2 - w / 2 - 22, 120, WID / 2 + w / 2 + 22, 168), 24, fill=(31, 95, 209))
    text(d, (WID / 2, 145), s, f, WHITE, anchor="mm")
    text(d, (WID / 2, 300), "BUS FARTS", ANTON(150), WHITE, anchor="mm", stroke=4, sfill=(60, 110, 20))
    text(d, (WID / 2, 420), "THE RESULTS", ANTON(60), MUTED, anchor="mm")
    rows = [("FART UP THE FRONT", res["front"]), ("FART DOWN THE BACK", res["back"]), ("CROP DUSTER", res["dust"])]
    y = 560
    for i, (lab, n) in enumerate(rows):
        a = max(0, min(1, (k - 0.15 * i) * 4))
        rr(d, (110, y - 70, 970, y + 70), 22, fill=(24, 38, 78, int(255 * a)))
        text(d, (150, y), lab, ANTON(50), (255, 255, 255, int(255 * a)), anchor="lm")
        text(d, (930, y + 4), str(n), ANTON(96), GREEN + (int(255 * a),), anchor="rm", stroke=3, sfill=(20, 40, 10, int(255 * a)))
        y += 175
    text(d, (WID / 2, y - 40), f"smelled it, of {res['onboard']} on board", SEMI(32), MUTED, anchor="mm")
    lines = ["The air-con pulls the air towards the back,", "so a fart up the front travels the whole bus.", "Down the back, only your neighbours cop it."]
    for i, s in enumerate(lines):
        text(d, (WID / 2, y + 60 + i * 50), s, SEMI(36), WHITE, anchor="mm")
    rr(d, (170, 1440, 910, 1560), 60, fill=GREEN)
    text(d, (WID / 2, 1500), "HAVE A GO YOURSELF", ANTON(54), NAVY, anchor="mm")
    text(d, (WID / 2, 1620), "nbbuswatch.github.io/bus-farts", BOLD(40), WHITE, anchor="mm")
    text(d, (WID / 2, 1780), "Made-up bus, made-up people, made-up air. Just a bit of fun.", SEMI(26), MUTED, anchor="mm")
    text(d, (WID / 2, 1830), "Ref " + REF, SEMI(24), (110, 125, 155), anchor="mm")
    return img


def main():
    rows = [json.loads(l) for l in open(FRAMES)]
    s1 = [r for r in rows if r["scene"] == 1]; s2 = [r for r in rows if r["scene"] == 2]
    res = {"front": s1[-1]["a"]["noses"], "back": s1[-1]["b"]["noses"], "dust": s2[-1]["a"]["noses"], "onboard": s1[-1]["a"]["onboard"]}
    tmp = tempfile.mkdtemp()
    raw = os.path.join(tmp, "v.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WID}x{HEI}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium", raw], stdin=subprocess.PIPE)
    last, XF = None, 10
    def emit(im):
        ff.stdin.write(im.convert("RGB").tobytes())
    cover = None
    def scaled(im):
        return im.resize((WID, HEI), Image.LANCZOS)
    for i, fr in enumerate(s1):
        im = scaled(frame_scene1(fr)); emit(im); last = im
        if i == int(len(s1) * 0.8):
            cover = im
    for i, fr in enumerate(s2):
        im = scaled(frame_scene2(fr))
        if i < XF: im = Image.blend(last.convert("RGB"), im.convert("RGB"), (i + 1) / XF)
        emit(im)
        if i == len(s2) - 1: last = im
    n_end = 4 * FPS
    for i in range(n_end):
        im = scaled(frame_end(res, i / FPS))
        if i < XF: im = Image.blend(last.convert("RGB"), im.convert("RGB"), (i + 1) / XF)
        emit(im)
        if i == n_end - 1: end_still = im
    ff.stdin.close(); ff.wait()
    total = (len(s1) + len(s2) + n_end) / FPS
    if MUSIC:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-i", MUSIC, "-filter_complex",
                        f"[1:a]atrim=0:{total},afade=t=out:st={total - 1.5}:d=1.5,volume=0.8[a]", "-map", "0:v", "-map", "[a]",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", OUT], check=True)
    else:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-c", "copy", "-movflags", "+faststart", OUT], check=True)
    base = os.path.splitext(OUT)[0]
    cover.convert("RGB").save(base + "-cover.png")
    end_still.convert("RGB").save(base + "-results.png")
    json.dump(res, open(base + "-results.json", "w"))
    print(json.dumps(res), f"{total:.1f}s")


if __name__ == "__main__":
    main()
