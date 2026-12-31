"""Realistic top-down render of a Northern Beaches single-deck low-entry bus interior, for the safest seat Reel.

render(scale) -> dict of RGBA layers, all the same size (the plan area, BUS_W x BUS_H plus margins, times scale):
  base       the bus: body, glass, floor, seats (patterned cloth), poles, driver's cab, doors, steps, wheelchair bay
  <group>    highlight layers to fade in over the base: rear (green), front (light green), side (amber),
             poor (orange), red (door safety areas, hatched), people (standing riders, top view)
Bus units: 440 wide x 960 long, front at the top, doors on the left (kerb side), driver on the right.
Drawn at 2x and scaled down for clean edges. Generic look only: no operator logos, numbers or faces.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BUS_W, BUS_H = 440, 960
MX, MY = 70, 80                      # margin around the bus inside the layer (bus units)
LW, LH = BUS_W + 2 * MX, BUS_H + 2 * MY

GREEN, LGREEN, AMBER, ORANGE, RED = (46, 170, 70), (140, 200, 80), (245, 180, 0), (240, 110, 20), (220, 40, 30)

# seats: (x0, y0, x1, y1) in bus units, facing f (forward) or s (side, back to the right wall), group
SEATS = []
for x in (22, 112):
    SEATS.append(((x, 232, x + 86, 294), "f", "front"))      # forward-facing 2-seat priority seat behind front door
for y in (205, 272, 339):
    SEATS.append(((356, y, 418, y + 60), "s", "side"))      # side-facing seats in the wheelchair area
for x in (22, 112):
    SEATS.append(((x, 318, x + 86, 380), "f", "low"))
for y in (430, 520):
    for x in (240, 330):
        SEATS.append(((x, y, x + 86, y + 62), "f", "low"))
for x in (22, 112):
    SEATS.append(((x, 640, x + 86, 702), "f", "poor"))       # just behind the centre door
for y in (760, 830):
    for x, g in ((22, "rearwin"), (112, "rear"), (240, "rear"), (330, "rearwin")):
        SEATS.append(((x, y, x + 86, y + 62), "f", g))
for i in range(5):
    SEATS.append(((22 + i * 80, 896, 96 + i * 80, 950), "f", "poor" if i == 2 else "back"))

RED_AREAS = [(6, 40, 172, 190), (6, 440, 172, 610)]
FRONT_DOOR, CENTRE_DOOR = (40, 190), (440, 610)
STEP_Y = (712, 748)
POLES = [(186, 50), (186, 200), (186, 300), (232, 410), (186, 420), (186, 625), (232, 625), (186, 712),
         (232, 712), (216, 790), (216, 860)]
STANDERS = [(90, 115, 0.15), (210, 470, -0.3), (95, 525, 0.4), (215, 590, 0.1), (213, 250, -0.2)]


def _moquette(w, h, seed):
    """bus seat cloth: deep blue with small teal, orange and white flecks"""
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3), np.float32)
    a[:] = (28, 44, 96)
    a += rng.normal(0, 7, (h, w, 1))
    for col, dens in (((40, 160, 170), .010), ((235, 120, 40), .006), ((225, 230, 240), .004)):
        m = rng.random((h, w)) < dens
        a[m] = col
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(.6))
    return im


def _floor(w, h, base, seed):
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3), np.float32)
    a[:] = base
    a += rng.normal(0, 5, (h, w, 1))
    m = rng.random((h, w)) < .012
    a[m] += 28
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(.5))


def _vgrad(w, h, top, bottom):
    t = np.linspace(0, 1, h)[:, None, None]
    a = np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t
    return Image.fromarray(np.repeat(a, w, 1).astype(np.uint8), "RGB")


def _rr_mask(size, box, r):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle(box, r, fill=255)
    return m


def render(scale=1.0, ss=2):
    k = scale * ss                    # pixels per bus unit while drawing

    def P(x, y):                      # bus units -> layer pixels (while drawing)
        return ((MX + x) * k, (MY + y) * k)

    def B(x0, y0, x1, y1):
        return (*P(x0, y0), *P(x1, y1))

    size = (int(LW * k), int(LH * k))
    im = Image.new("RGBA", size, (0, 0, 0, 0))

    # shadow under the bus
    sh = Image.new("L", size, 0)
    ImageDraw.Draw(sh).rounded_rectangle(B(-6, 6, BUS_W + 6, BUS_H + 22), 60 * k, fill=150)
    im.paste((10, 25, 50, 255), (0, 0), sh.filter(ImageFilter.GaussianBlur(14 * k)))
    d = ImageDraw.Draw(im)

    # body shell and wall glass
    d.rounded_rectangle(B(-14, -16, BUS_W + 14, BUS_H + 14), 56 * k, fill=(214, 219, 224))       # white-ish roof edge
    d.rounded_rectangle(B(-10, -12, BUS_W + 10, BUS_H + 10), 52 * k, fill=(60, 68, 78))
    for side in (-10, BUS_W + 2):                                                                 # side windows
        for y0 in range(30, BUS_H - 40, 120):
            g = _vgrad(int(8 * k), int(104 * k), (150, 200, 235), (90, 140, 190))
            im.paste(g, (int((MX + side) * k), int((MY + y0) * k)))
    # floor: lower deck and raised rear
    fl = _floor(size[0], size[1], (176, 180, 184), 3)
    fr = _floor(size[0], size[1], (160, 165, 170), 4)
    im.paste(fl, (0, 0), _rr_mask(size, B(0, 0, BUS_W, BUS_H), 40 * k))
    m = _rr_mask(size, B(0, 0, BUS_W, BUS_H), 40 * k)
    ImageDraw.Draw(m).rectangle(B(-20, -20, BUS_W + 20, STEP_Y[1]), fill=0)
    im.paste(fr, (0, 0), m)
    d = ImageDraw.Draw(im)
    # aisle centre line (darker vinyl strip)
    d.rectangle(B(206, 160, 226, STEP_Y[0]), fill=(166, 170, 175))
    # steps up to the raised rear: three treads with yellow nosing
    for i in range(3):
        y = STEP_Y[0] + i * 12
        d.rectangle(B(4, y, BUS_W - 4, y + 12), fill=(150 - i * 8, 154 - i * 8, 160 - i * 8))
        d.rectangle(B(4, y, BUS_W - 4, y + 3), fill=(250, 200, 20))
    # windscreen, dash and wipers
    d.rounded_rectangle(B(12, -10, BUS_W - 12, 14), 18 * k, fill=(70, 110, 150))
    ws = _vgrad(int((BUS_W - 40) * k), int(16 * k), (170, 215, 245), (90, 140, 185))
    im.paste(ws, (int((MX + 20) * k), int((MY - 8) * k)), _rr_mask(ws.size, (0, 0, ws.size[0], ws.size[1]), 8 * k))
    d = ImageDraw.Draw(im)
    d.rectangle(B(4, 14, BUS_W - 4, 34), fill=(40, 44, 50))                                      # dashboard
    d.line((*P(120, 4), *P(200, -6)), fill=(30, 30, 30), width=int(3 * k))
    d.line((*P(260, 4), *P(340, -6)), fill=(30, 30, 30), width=int(3 * k))
    # driver's cab: seat, wheel, screen
    d.rounded_rectangle(B(312, 36, 432, 168), 10 * k, fill=(120, 128, 138))
    d.rounded_rectangle(B(338, 78, 406, 150), 16 * k, fill=(30, 32, 36))                          # driver's seat
    d.rounded_rectangle(B(338, 138, 406, 154), 6 * k, fill=(18, 18, 20))
    d.ellipse(B(344, 44, 400, 78), outline=(20, 20, 22), width=int(6 * k))                       # steering wheel
    d.line((*P(300, 166), *P(BUS_W - 4, 166)), fill=(200, 225, 240), width=int(6 * k))           # cab screen (glass)
    d.line((*P(300, 36), *P(300, 166)), fill=(200, 225, 240), width=int(5 * k))
    # doors: gaps in the left wall with glass leaves and yellow edges
    for a, b in (FRONT_DOOR, CENTRE_DOOR):
        d.rectangle(B(-12, a, 2, b), fill=(176, 180, 184))
        mid = (a + b) / 2
        for y0, y1 in ((a, mid - 2), (mid + 2, b)):
            d.rectangle(B(-14, y0, -4, y1), fill=(150, 195, 225))
            d.rectangle(B(-14, y0, -4, y0 + 4), fill=(250, 200, 20))
            d.rectangle(B(-14, y1 - 4, -4, y1), fill=(250, 200, 20))
        for yy in range(int(a) + 6, int(b) - 4, 9):                                                # tactile strip
            for xx in range(6, 22, 8):
                d.ellipse(B(xx, yy, xx + 4, yy + 4), fill=(235, 190, 30))
    # wheelchair bay: blue floor marking and symbol
    d.rounded_rectangle(B(210, 196, 350, 396), 12 * k, fill=(62, 104, 165))
    d.rounded_rectangle(B(216, 202, 344, 390), 10 * k, outline=(235, 240, 250), width=int(3 * k))
    cx, cy = 280, 296
    w = int(5 * k)
    d.ellipse(B(cx - 8, cy - 46, cx + 8, cy - 30), fill="white")
    d.line((*P(cx - 2, cy - 26), *P(cx - 4, cy + 2), *P(cx + 22, cy + 2), *P(cx + 30, cy + 24)), fill="white", width=w)
    d.line((*P(cx - 4, cy - 14), *P(cx + 16, cy - 14)), fill="white", width=w)
    d.arc(B(cx - 34, cy - 14, cx + 18, cy + 38), 60, 300, fill="white", width=w)
    # wheel arch humps (front axle under the priority seat, rear axle under the raised section)
    for y0 in (800,):
        for x0 in (0, BUS_W - 22):
            d.rounded_rectangle(B(x0, y0 - 40, x0 + 22, y0 + 70), 10 * k, fill=(140, 145, 150))

    # seats
    cloth = _moquette(size[0], size[1], 7)
    shadow = Image.new("L", size, 0)
    sd = ImageDraw.Draw(shadow)
    for (x0, y0, x1, y1), f, g in SEATS:
        sd.rounded_rectangle(B(x0 + 3, y0 + 7, x1 + 1, y1 + 9), 12 * k, fill=170)
    im.paste((0, 0, 0, 255), (0, 0), shadow.filter(ImageFilter.GaussianBlur(5 * k)).point(lambda v: v * .55))
    for (x0, y0, x1, y1), f, g in SEATS:
        if f == "f":
            cush, back = (x0 + 4, y0 + 2, x1 - 4, y1 - 16), (x0 + 1, y1 - 20, x1 - 1, y1)
        else:
            cush, back = (x0 + 2, y0 + 4, x1 - 16, y1 - 4), (x1 - 20, y0 + 1, x1, y1 - 1)
        im.paste(cloth, (0, 0), _rr_mask(size, B(*cush), 11 * k))
        # light from the top left on the cushion
        hl = Image.new("L", size, 0)
        ImageDraw.Draw(hl).rounded_rectangle(B(cush[0] + 3, cush[1] + 3, cush[2] - 12, cush[1] + 14), 7 * k, fill=55)
        im.paste((255, 255, 255, 255), (0, 0), hl.filter(ImageFilter.GaussianBlur(4 * k)))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle(B(*back), 8 * k, fill=(22, 30, 62))                                    # backrest shell
        if f == "f":
            d.rounded_rectangle(B(back[0] + 3, back[1] + 2, back[2] - 3, back[1] + 7), 4 * k, fill=(70, 84, 130))
            d.rounded_rectangle(B(x0 + 26, y1 - 6, x1 - 26, y1 - 2), 2 * k, fill=(205, 210, 216))  # grab handle
        else:
            d.rounded_rectangle(B(back[0] + 2, back[1] + 3, back[0] + 7, back[3] - 3), 4 * k, fill=(70, 84, 130))
    # yellow grab poles seen from above
    for x, y in POLES:
        d.ellipse(B(x - 7, y - 7, x + 7, y + 7), fill=(200, 150, 0))
        d.ellipse(B(x - 5, y - 6, x + 3, y + 2), fill=(255, 215, 60))
    d.text(P(BUS_W / 2, -44), "FRONT", fill=(15, 39, 71), anchor="mm", font=_font(int(26 * k)))

    layers = {"base": im}

    # ---- highlight layers ----
    def glow(groups, col, alpha=150, line=True):
        lay = Image.new("RGBA", size, (0, 0, 0, 0))
        m = Image.new("L", size, 0)
        md = ImageDraw.Draw(m)
        for (x0, y0, x1, y1), f, g in SEATS:
            if g in groups:
                md.rounded_rectangle(B(x0 - 1, y0 - 1, x1 + 1, y1 + 1), 13 * k, fill=255)
        halo = m.filter(ImageFilter.GaussianBlur(10 * k)).point(lambda v: min(255, int(v * 1.4)))
        lay.paste((*col, 255), (0, 0), halo.point(lambda v: int(v * .55)))
        lay.paste((*col, 255), (0, 0), m.point(lambda v: int(v * alpha / 255)))
        if line:
            ld = ImageDraw.Draw(lay)
            for (x0, y0, x1, y1), f, g in SEATS:
                if g in groups:
                    ld.rounded_rectangle(B(x0 - 1, y0 - 1, x1 + 1, y1 + 1), 13 * k, outline=(255, 255, 255, 230),
                                         width=int(3 * k))
        return lay

    layers["rear"] = glow({"rear", "rearwin"}, GREEN, 105)
    tick = Image.new("RGBA", size, (0, 0, 0, 0))
    td = ImageDraw.Draw(tick)
    for (x0, y0, x1, y1), f, g in SEATS:
        if g == "rearwin":
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 - 6
            td.ellipse(B(cx - 15, cy - 15, cx + 15, cy + 15), fill=(255, 255, 255, 255))
            td.line((*P(cx - 8, cy), *P(cx - 2, cy + 7), *P(cx + 9, cy - 7)), fill=(20, 130, 50, 255),
                    width=int(5 * k), joint="curve")
    layers["rear"].alpha_composite(tick)
    layers["front"] = glow({"front", "low"}, LGREEN, 80)
    layers["side"] = glow({"side", "back"}, AMBER, 110)
    layers["poor"] = glow({"poor"}, ORANGE, 125)

    red = Image.new("RGBA", size, (0, 0, 0, 0))
    rm = Image.new("L", size, 0)
    for bx in RED_AREAS:
        ImageDraw.Draw(rm).rounded_rectangle(B(*bx), 14 * k, fill=255)
    red.paste((*RED, 255), (0, 0), rm.filter(ImageFilter.GaussianBlur(9 * k)).point(lambda v: int(v * .45)))
    red.paste((*RED, 255), (0, 0), rm.point(lambda v: int(v * .5)))
    hatch = Image.new("L", size, 0)
    hd = ImageDraw.Draw(hatch)
    for s in range(-400, 1400, 26):
        hd.line((*P(s, 0), *P(s - 900, 900)), fill=120, width=int(6 * k))
    red.paste((255, 255, 255, 255), (0, 0), Image.fromarray(np.minimum(np.array(hatch), np.array(rm) // 2)))
    rd = ImageDraw.Draw(red)
    for x0, y0, x1, y1 in RED_AREAS:
        rd.rounded_rectangle(B(x0, y0, x1, y1), 14 * k, outline=(255, 255, 255, 235), width=int(3 * k))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rd.regular_polygon((*P(cx, cy), 30 * k), 3, rotation=0, fill=(255, 255, 255, 255))
        rd.text(P(cx, cy + 6), "!", fill=(200, 30, 20, 255), anchor="mm", font=_font(int(32 * k)))
    layers["red"] = red

    ppl = Image.new("RGBA", size, (0, 0, 0, 0))
    psh = Image.new("L", size, 0)
    for x, y, a in STANDERS:
        ImageDraw.Draw(psh).ellipse(B(x - 24, y - 12, x + 28, y + 22), fill=160)
    ppl.paste((0, 0, 0, 255), (0, 0), psh.filter(ImageFilter.GaussianBlur(6 * k)))
    pd = ImageDraw.Draw(ppl)
    rnd = random.Random(5)
    for x, y, a in STANDERS:
        shirt = rnd.choice([(196, 60, 50), (60, 90, 150), (90, 120, 80), (150, 110, 70), (110, 70, 130)])
        dx, dy = 22 * math.cos(a), 22 * math.sin(a)
        pd.ellipse(B(x - 24, y - 14, x + 24, y + 14), fill=shirt)                                   # shoulders
        pd.ellipse(B(x - 4 - dx * .9, y - 4 - dy * .9, x + 4 - dx * .9, y + 4 - dy * .9), fill=shirt)
        pd.ellipse(B(x - 12, y - 12, x + 12, y + 12), fill=(52, 38, 30))                            # head, hair
        pd.ellipse(B(x - 8, y - 9, x + 2, y - 1), fill=(90, 70, 55))
        pd.ellipse(B(x + 14, y - 34, x + 38, y - 10), fill=(220, 40, 30, 255))                      # warning dot
        pd.text(P(x + 26, y - 21), "!", fill="white", anchor="mm", font=_font(int(20 * k)))
    layers["people"] = ppl

    out = {}
    for name, lay in layers.items():
        out[name] = lay.resize((int(LW * scale), int(LH * scale)), Image.LANCZOS)
    return out


def bus_xy(x, y, scale=1.0):
    """bus units -> pixel in a layer returned by render(scale)"""
    return ((MX + x) * scale, (MY + y) * scale)


_FONT = {}


def _font(sz):
    from card_styles import F
    return F(sz, "Black")
