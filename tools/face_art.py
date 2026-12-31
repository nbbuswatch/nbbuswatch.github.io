"""Bus Watch surfer face, "Classic HD" look (picked 11 Dec 2026): tanned, blonde, zinc on the nose, navy outlines,
soft shading. Wears his backwards Bus Watch-blue cap, or a Santa hat over Christmas (1 to 25 Dec, Sydney time).

mood 0..4 = Good (laughing), Fair (smile), Poor (gritted teeth, sweat), Bad (open frown, sweat),
Extremely bad (wailing, tears); 5 = NEW RECORD: red-faced, screaming, steam out the ears.
weather: None / "hot" (sun, red cheeks, sweat) / "rain" / "storm" (soaked hair, drips; card_styles.surfer_face
adds the cloud). Drawn 4x big and shrunk for smooth edges. Returns RGBA size x size.

  python tools/face_art.py OUTDIR   -> every mood, both hats, each weather, as PNG sheets
"""
import os
from datetime import datetime
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

NAVY = (15, 39, 71)


def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def bez(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return out


STYLES = {1: dict(es=1.05, name="Classic HD", outline=NAVY, ow=.030, shade="grad", drop=True)}


def santa_season(now=None):
    """Santa hat from 1 to 25 December, Sydney time (cap back from 26 Dec). BW_FACE_HAT=santa|cap overrides (for testing)."""
    o = os.environ.get("BW_FACE_HAT")
    if o in ("santa", "cap"):
        return o == "santa"
    if now is None:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo("Australia/Sydney"))
    return now.month == 12 and now.day <= 25


class Painter:
    def __init__(self, size, style, k=4):
        self.S = STYLES[style]
        self.k = k
        self.W = W = size * k
        self.size = size
        self.im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        self.yy, self.xx = np.mgrid[0:W, 0:W].astype(np.float32)
        self.r = W * .30
        self.cx, self.cy = W * .5, W * .60
        self.sil = Image.new("L", (W, W), 0)   # union of everything drawn: drop shadow / sticker border

    # --- masks
    def m(self, fn):
        mk = Image.new("L", (self.W, self.W), 0)
        fn(ImageDraw.Draw(mk))
        return mk

    def ell(self, box):
        return self.m(lambda d: d.ellipse(box, fill=255))

    def poly(self, pts):
        return self.m(lambda d: d.polygon(pts, fill=255))

    def dilate(self, mk, w):
        if w <= 0:
            return mk
        b = mk.filter(ImageFilter.GaussianBlur(w * .5))
        return b.point(lambda v: 0 if v < 3 else min(255, int(v * 6)))

    def solid(self, mk, col, alpha=1.0):
        lay = Image.new("RGBA", (self.W, self.W), tuple(int(c) for c in col) + (0,))
        lay.putalpha(mk.point(lambda v: int(v * alpha)) if alpha != 1 else mk)
        self.im.alpha_composite(lay)

    def arr(self, rgb, mk, alpha=1.0):
        a = np.asarray(mk, np.float32) * alpha
        lay = np.dstack([np.clip(rgb, 0, 255), a]).astype(np.uint8)
        self.im.alpha_composite(Image.fromarray(lay, "RGBA"))

    # --- painting a part in the style
    def part(self, mk, base, light=None, rad=None, ow=None, hi=.35, lo=.30, spec=False, cel=True, outline=True):
        S, r = self.S, self.r
        base = hx(base) if isinstance(base, str) else base
        self.sil = ImageChops.lighter(self.sil, mk)
        w = (S["ow"] if ow is None else ow) * r
        if S["outline"] and outline and w > 0:
            self.solid(self.dilate(mk, w), S["outline"])
        light = light or (self.cx - r * .5, self.cy - r * .7)
        rad = rad or r * 2.1
        hic = lerp(base, (255, 248, 235), hi)
        loc = lerp(base, (60, 25, 30), lo)
        sh = S["shade"]
        if sh in ("grad", "emoji"):
            t = np.clip(np.sqrt((self.xx - light[0]) ** 2 + (self.yy - light[1]) ** 2) / rad, 0, 1)
            if sh == "emoji":
                t = t ** .85
                hic = lerp(base, (255, 250, 240), hi * 1.3)
                loc = lerp(base, (50, 20, 25), lo * 1.3)
            rgb = np.array(hic)[None, None] * (1 - t[..., None]) + np.array(loc)[None, None] * t[..., None]
            self.arr(rgb, mk)
            if sh == "emoji":   # rim darkening + specular
                inner = mk.filter(ImageFilter.GaussianBlur(r * .08))
                rim = ImageChops.subtract(mk, inner)
                self.solid(rim, lerp(base, (40, 15, 20), .6), .55)
                if spec:
                    self.spec(mk, light)
        else:   # cel: flat base + hard crescent shadow away from the light
            self.solid(mk, base)
            if cel:
                d = int(r * .10)
                sh_ = Image.new("L", mk.size, 0)
                sh_.paste(mk, (-d, -int(d * 1.2)))
                crescent = ImageChops.subtract(mk, sh_)
                shc = lerp(base, (70, 30, 40), .28)
                if S.get("halftone") and base[0] + base[1] + base[2] < 700:
                    p = r * .075
                    gx = (self.xx % p) - p / 2
                    gy = ((self.yy + (self.xx // p % 2) * p / 2) % p) - p / 2
                    dots = ((gx ** 2 + gy ** 2) < (p * .3) ** 2).astype(np.float32) * 255
                    half = Image.fromarray(dots.astype(np.uint8), "L")
                    # halftone band just inside the crescent
                    sh2 = Image.new("L", mk.size, 0)
                    sh2.paste(mk, (-d * 3, -int(d * 3.6)))
                    band = ImageChops.multiply(ImageChops.subtract(mk, sh2), half)
                    self.solid(band, shc, .7)
                self.solid(crescent, shc)
            if spec:
                self.spec(mk, light, hard=True)

    def spec(self, mk, light, hard=False):
        r = self.r
        bb = mk.getbbox()
        if not bb:
            return
        x0, y0, x1, y1 = bb
        w, h = x1 - x0, y1 - y0
        sx, sy = x0 + w * .30, y0 + h * .24
        g = self.m(lambda d: d.ellipse((sx - w * .14, sy - h * .07, sx + w * .14, sy + h * .07), fill=255))
        g = g.rotate(28, center=(sx, sy), resample=Image.BICUBIC)
        if not hard:
            g = g.filter(ImageFilter.GaussianBlur(r * .03))
        g = ImageChops.multiply(g, mk)
        self.solid(g, (255, 255, 255), .55 if not hard else .8)

    def line(self, pts, col=None, w=.05, joint=True):
        col = col or (self.S["outline"] or NAVY)
        d = ImageDraw.Draw(self.im)
        wi = int(w * self.r)
        d.line(pts, fill=tuple(int(c) for c in col), width=wi, joint="curve")
        for p in (pts[0], pts[-1]):
            d.ellipse((p[0] - wi / 2, p[1] - wi / 2, p[0] + wi / 2, p[1] + wi / 2), fill=tuple(int(c) for c in col))

    def fin(self):
        S, r, W = self.S, self.r, self.W
        out = self.im
        if S.get("sticker") or S.get("drop"):
            base = Image.new("RGBA", (W, W), (0, 0, 0, 0))
            sil = self.dilate(self.sil, r * (.16 if S.get("sticker") else .0))
            sh = Image.new("RGBA", (W, W), (10, 25, 50, 0))
            sh.putalpha(sil.filter(ImageFilter.GaussianBlur(r * .05)).point(lambda v: int(v * .30)))
            base.alpha_composite(sh, (int(r * .02), int(r * .06)))
            if S.get("sticker"):
                wl = Image.new("RGBA", (W, W), (255, 255, 255, 0))
                wl.putalpha(sil)
                base.alpha_composite(wl)
                ol = self.dilate(sil, r * .02)
                edge = Image.new("RGBA", (W, W), (215, 222, 232, 0))
                edge.putalpha(ImageChops.subtract(ol, sil))
                base.alpha_composite(edge)
            base.alpha_composite(out)
            out = base
        return out.resize((self.size, self.size), Image.LANCZOS)


def draw(mood, size=300, weather=None, hat=None):
    """hat: "santa", "cap" or None (by date, see santa_season)."""
    if hat is None:
        hat = "santa" if santa_season() else "cap"
    P = Painter(size, 1)
    S = P.S
    st = int(round(max(0, min(5, mood))))
    r, cx, cy = P.r, P.cx, P.cy
    skin = "#eaa46c" if st != 5 else "#e2553d"
    hair = "#f5c93f"
    wet = weather in ("rain", "storm")
    if wet:
        hair = "#c39a2e"   # soaked, darker hair
    oc = S["outline"] or NAVY
    flat = S["shade"] == "cel"

    # hair tufts at the sides (behind the head)
    for sgn in (-1, 1):
        x = cx + sgn * r * .92
        pts = [(x - sgn * r * .15, cy - r * .55), (x + sgn * r * .36, cy - r * .44), (x + sgn * r * .16, cy - r * .30),
               (x + sgn * r * .38, cy - r * .16), (x + sgn * r * .14, cy - r * .04), (x + sgn * r * .28, cy + r * .12),
               (x - sgn * r * .08, cy + r * .06)]
        P.part(P.poly(pts), hair, hi=.25, lo=.25)
    # ears
    for sgn in (-1, 1):
        ex = cx + sgn * r * .97
        P.part(P.ell((ex - r * .16, cy - r * .02, ex + r * .16, cy + r * .34)), skin, hi=.2, lo=.25)
        if not flat:
            P.solid(P.ell((ex - r * .07, cy + r * .06, ex + r * .07, cy + r * .26)), lerp(hx(skin), (120, 50, 40), .35), .6)
    # head
    head = P.ell((cx - r, cy - r * .98, cx + r, cy + r * 1.02))
    P.part(head, skin, light=(cx - r * .45, cy - r * .35), rad=r * 1.9, hi=.40, lo=.32, spec=True)
    # freckles
    rr = random.Random(3)
    for sgn in (-1, 1):
        for i in range(4):
            fx = cx + sgn * r * (.52 + rr.uniform(-.1, .14))
            fy = cy + r * (.18 + rr.uniform(-.04, .1))
            q = r * .022
            P.solid(P.ell((fx - q, fy - q, fx + q, fy + q)), lerp(hx(skin), (120, 55, 30), .45), .8)
    # blush when happy
    if st <= 1:
        for sgn in (-1, 1):
            bx, by_ = cx + sgn * r * .60, cy + r * .40
            bm = P.ell((bx - r * .16, by_ - r * .09, bx + r * .16, by_ + r * .09))
            if not flat:
                bm = bm.filter(ImageFilter.GaussianBlur(r * .04))
            P.solid(bm, hx("#f27c74"), .75)

    # ---- hat
    if hat == "santa":
        red = "#d8242c"
        cone = bez((cx - r * 1.0, cy - r * .50), (cx - r * .92, cy - r * 1.50), (cx + r * .30, cy - r * 1.85), (cx + r * 1.18, cy - r * 1.02)) + \
            bez((cx + r * 1.18, cy - r * 1.02), (cx + r * .82, cy - r * 1.22), (cx + r * .78, cy - r * .86), (cx + r * 1.0, cy - r * .50))
        P.part(P.poly(cone), red, light=(cx - r * .55, cy - r * 1.45), rad=r * 2.0, hi=.28, lo=.38, spec=True)
        # fold crease
        if S["shade"] != "cel":
            cr = P.m(lambda d: d.line(bez((cx + r * .55, cy - r * .62), (cx + r * .55, cy - r * 1.05), (cx + r * .78, cy - r * 1.22), (cx + r * 1.08, cy - r * 1.06), 30), fill=255, width=int(r * .06)))
            P.solid(cr.filter(ImageFilter.GaussianBlur(r * .03)), (90, 10, 20), .45)
        else:
            P.line(bez((cx + r * .58, cy - r * .62), (cx + r * .56, cy - r * 1.02), (cx + r * .78, cy - r * 1.20), (cx + r * 1.02, cy - r * 1.08), 30),
                   col=lerp(hx(red), (60, 0, 10), .45), w=.035)
        # fluffy fur band
        def fluff(box, n_top, seed, bump=.085):
            x0, y0, x1, y1 = box
            def f(d):
                d.rounded_rectangle(box, radius=int((y1 - y0) * .5), fill=255)
                rq = random.Random(seed)
                for i in range(n_top + 1):
                    x = x0 + (x1 - x0) * i / n_top
                    for y in (y0 + r * .02, y1 - r * .02):
                        q = r * bump * rq.uniform(.8, 1.15)
                        d.ellipse((x - q, y - q, x + q, y + q), fill=255)
            return P.m(f)
        band = fluff((cx - r * 1.10, cy - r * .74, cx + r * 1.10, cy - r * .38), 12, 7)
        fur = "#fbfbf8"
        P.part(band, fur, light=(cx - r * .6, cy - r * .9), rad=r * 2.4, hi=.2, lo=.22)
        if not flat:   # fur texture: soft grey tufts
            rq = random.Random(11)
            tex = P.m(lambda d: [d.ellipse((x - q, y - q, x + q, y + q), fill=255) for x, y, q in
                                 [(cx + rq.uniform(-1.0, 1.0) * r, cy - r * rq.uniform(.42, .70), r * rq.uniform(.03, .06)) for _ in range(70)]])
            tex = ImageChops.multiply(tex.filter(ImageFilter.GaussianBlur(r * .015)), band)
            P.solid(tex, (196, 204, 214), .22)
        # pompom
        px, py = cx + r * 1.16, cy - r * 1.0
        pom = P.m(lambda d: [d.ellipse((px - q, py - q, px + q, py + q), fill=255) for q in [r * .2]] +
                  [d.ellipse((px + r * .17 * math.cos(a) - r * .08, py + r * .17 * math.sin(a) - r * .08,
                              px + r * .17 * math.cos(a) + r * .08, py + r * .17 * math.sin(a) + r * .08), fill=255)
                   for a in [i * math.pi / 5 for i in range(10)]])
        P.part(pom, fur, light=(px - r * .1, py - r * .15), rad=r * .5, hi=.2, lo=.25, spec=True)
        # blonde fringe: a few curled locks poking out under the band
        for i, (x, sw) in enumerate(((-.50, -1), (-.27, -1), (-.04, 1), (.20, 1), (.43, 1))):
            x0 = cx + x * r
            ln = r * (.20 if i % 2 else .26)
            lock = bez((x0 - r * .11, cy - r * .42), (x0 - r * .08, cy - r * .30), (x0 + sw * r * .02, cy - r * .42 + ln * .8), (x0 + sw * r * .10, cy - r * .42 + ln), 14) + \
                bez((x0 + sw * r * .10, cy - r * .42 + ln), (x0 + sw * r * .02, cy - r * .42 + ln * .45), (x0 + r * .10, cy - r * .36), (x0 + r * .12, cy - r * .42), 14)
            P.part(P.poly(lock), hair, ow=(S["ow"] * .6), hi=.3, lo=.25, cel=False, light=(x0 - r * .1, cy - r * .45), rad=r * .5)
    else:   # backwards Bus Watch-blue cap, brim sticking out the back
        cap = "#1f5fbf"
        br = P.ell((cx + r * .05, cy - r * 1.20, cx + r * 1.42, cy - r * .70)).rotate(14, center=(cx + r * .7, cy - r * .95), resample=Image.BICUBIC)
        P.part(br, "#174a96", light=(cx + r * .4, cy - r * 1.2), rad=r * 1.4, hi=.2, lo=.3)
        crown = P.m(lambda d: d.chord((cx - r * 1.05, cy - r * 1.15, cx + r * 1.05, cy + r * .45), 180, 360, fill=255))
        P.part(crown, cap, light=(cx - r * .5, cy - r * 1.05), rad=r * 1.9, hi=.30, lo=.35, spec=True)
        # strap gap at the front with a tuft of blonde hair
        gap = P.m(lambda d: d.chord((cx - r * .27, cy - r * .64, cx + r * .27, cy - r * .06), 180, 360, fill=255))
        P.part(gap, hair, ow=S["ow"] * .8, light=(cx - r * .1, cy - r * .55), rad=r * .45, hi=.3, lo=.25)
        P.line([(cx, cy - r * 1.10), (cx, cy - r * .64)], lerp(hx(cap), (10, 30, 70), .45), .025)   # crown seam
        P.line([(cx - r * 1.03, cy - r * .35), (cx + r * 1.03, cy - r * .35)], NAVY, .03)   # band edge
        bt = r * .075
        P.part(P.ell((cx - bt, cy - r * 1.15 - bt * .3, cx + bt, cy - r * 1.15 + bt * 1.7)), cap, ow=S["ow"] * .6, hi=.4, lo=.2)   # button
        for sgn in (-1, 1):   # a couple of locks curling out under the cap at the temples
            x0 = cx + sgn * r * .66
            lock = bez((x0 - r * .10, cy - r * .36), (x0 - r * .07, cy - r * .26), (x0 + sgn * r * .03, cy - r * .20), (x0 + sgn * r * .12, cy - r * .16), 14) + \
                bez((x0 + sgn * r * .12, cy - r * .16), (x0 + sgn * r * .04, cy - r * .26), (x0 + r * .10, cy - r * .30), (x0 + r * .12, cy - r * .36), 14)
            P.part(P.poly(lock), hair, ow=(S["ow"] * .6), hi=.3, lo=.25, cel=False, light=(x0 - r * .1, cy - r * .4), rad=r * .4)

    # ---- face features
    lw = .045
    by = cy - r * .17
    for sgn in (-1, 1):   # brows
        xo, xi = cx + sgn * r * .60, cx + sgn * r * .16
        bc = lerp(hx("#b8862a"), (60, 40, 10), .5) if not S["outline"] else oc
        if st == 0:
            P.line(bez((xo, by + r * .02), (xo - sgn * r * -.0, by - r * .12), (xi, by - r * .12), (xi, by), 12), bc, .06)
        elif st == 1:
            P.line(bez((xo, by), (xo, by - r * .08), (xi, by - r * .10), (xi, by - r * .04), 12), bc, .06)
        elif st == 5:
            P.line([(xo, by - r * .12), (xi, by + r * .08)], bc, .09)
        else:
            rise = [0, 0, .10, .14, .20][st] * r
            drop = [0, 0, .02, .05, .08][st] * r
            P.line([(xo, by + drop), (xi, by - rise)], bc, .065)
    ey = cy + r * .05
    for sgn in (-1, 1):   # eyes
        ex = cx + sgn * r * .37
        if st == 0:
            P.line(bez((ex - r * .14, ey + r * .03), (ex - r * .08, ey - r * .1), (ex + r * .08, ey - r * .1), (ex + r * .14, ey + r * .03), 12), oc, .055)
        elif st == 4:
            P.line([(ex - sgn * r * .14, ey - r * .07), (ex + sgn * r * .02, ey + r * .01), (ex - sgn * r * .14, ey + r * .08)], oc, .05)
        else:
            es = S.get('es', 1)
            ww, hh = es * r * [0, .13, .15, .16, 0, .16][st], es * r * [0, .15, .17, .18, 0, .15][st]
            P.part(P.ell((ex - ww, ey - hh, ex + ww, ey + hh)), "#ffffff", ow=S["ow"] * .7 if S["outline"] else 0, hi=0, lo=.12,
                   light=(ex - ww * .3, ey - hh * .4), rad=ww * 2.2, cel=False)
            ir = es * r * ([0, .095, .075, .075, 0, .045][st])
            iy = ey + (r * .02 if st == 1 else 0)
            if st == 5:
                P.solid(P.ell((ex - ir, iy - ir, ex + ir, iy + ir)), NAVY)
            else:
                iris = P.ell((ex - ir, iy - ir, ex + ir, iy + ir))
                P.part(iris, "#2f8fd6", light=(ex, iy + ir * .6), rad=ir * 1.6, hi=.35, lo=.45, outline=False, cel=False)
                pq = ir * .52
                P.solid(P.ell((ex - pq, iy - pq, ex + pq, iy + pq)), (12, 22, 40))
                hq = ir * .36
                P.solid(P.ell((ex - ir * .55 - hq, iy - ir * .55 - hq, ex - ir * .55 + hq, iy - ir * .55 + hq)), (255, 255, 255))
                hq2 = ir * .16
                P.solid(P.ell((ex + ir * .4 - hq2, iy + ir * .35 - hq2, ex + ir * .4 + hq2, iy + ir * .35 + hq2)), (255, 255, 255), .9)
    # nose + zinc
    nose = P.m(lambda d: d.rounded_rectangle((cx - r * .12, cy + r * .12, cx + r * .12, cy + r * .34), radius=int(r * .10), fill=255))
    P.part(nose, lerp(hx(skin), (200, 100, 70), .25), hi=.25, lo=.2, ow=S["ow"] * .7)
    zinc = P.m(lambda d: d.rounded_rectangle((cx - r * .10, cy + r * .15, cx + r * .10, cy + r * .24), radius=int(r * .05), fill=255))
    P.solid(zinc, (255, 255, 255), .95)
    # mouth
    my = cy + r * .60
    dark, tongue = "#6d1424", "#f06a78"
    if st == 0:
        mo = P.m(lambda d: d.chord((cx - r * .46, my - r * .30, cx + r * .46, my + r * .36), 0, 180, fill=255))
        P.part(mo, dark, ow=S["ow"], hi=.1, lo=.3, cel=False)
        P.solid(ImageChops.multiply(P.m(lambda d: d.rectangle((cx - r * .5, my - r * .05, cx + r * .5, my + r * .07), fill=255)), mo), (255, 255, 255))
        P.solid(ImageChops.multiply(P.ell((cx - r * .24, my + r * .13, cx + r * .24, my + r * .44)), mo), hx(tongue))
    elif st == 1:
        mo = P.m(lambda d: d.chord((cx - r * .36, my - r * .22, cx + r * .36, my + r * .24), 0, 180, fill=255))
        P.part(mo, dark, ow=S["ow"], hi=.1, lo=.3, cel=False)
        P.solid(ImageChops.multiply(P.m(lambda d: d.rectangle((cx - r * .4, my - r * .03, cx + r * .4, my + r * .06), fill=255)), mo), (255, 255, 255))
        P.solid(ImageChops.multiply(P.ell((cx - r * .16, my + r * .10, cx + r * .16, my + r * .32)), mo), hx(tongue))
    elif st == 2:
        mo = P.m(lambda d: d.rounded_rectangle((cx - r * .40, my - r * .12, cx + r * .40, my + r * .12), radius=int(r * .09), fill=255))
        P.part(mo, "#ffffff", ow=S["ow"] * 1.1, hi=0, lo=.1, cel=False)
        P.line([(cx - r * .38, my), (cx + r * .38, my)], oc, .025)
        for j in range(1, 6):
            x = cx - r * .40 + j * r * .133
            P.line([(x, my - r * .10), (x, my + r * .10)], oc, .02)
    elif st == 3:
        mo = P.m(lambda d: d.chord((cx - r * .36, my - r * .10, cx + r * .36, my + r * .42), 180, 360, fill=255))
        P.part(mo, dark, ow=S["ow"], hi=.1, lo=.3, cel=False)
        P.solid(ImageChops.multiply(P.m(lambda d: d.rectangle((cx - r * .4, my - r * .1, cx + r * .4, my + r * .0), fill=255)), mo), (255, 255, 255))
    elif st == 5:
        mo = P.m(lambda d: d.rounded_rectangle((cx - r * .40, my - r * .26, cx + r * .40, my + r * .38), radius=int(r * .22), fill=255))
        P.part(mo, "#5a0e1a", ow=S["ow"], hi=.1, lo=.3, cel=False)
        P.solid(ImageChops.multiply(P.m(lambda d: d.rectangle((cx - r * .4, my - r * .26, cx + r * .4, my - r * .12), fill=255)), mo), (255, 255, 255))
        P.solid(ImageChops.multiply(P.ell((cx - r * .26, my + r * .10, cx + r * .26, my + r * .44)), mo), hx(tongue))
    else:
        mo = P.ell((cx - r * .28, my - r * .22, cx + r * .28, my + r * .30))
        P.part(mo, dark, ow=S["ow"], hi=.1, lo=.3, cel=False)
        P.solid(ImageChops.multiply(P.ell((cx - r * .2, my + r * .06, cx + r * .2, my + r * .36)), mo), hx(tongue))
    if S["outline"] is None and st in (1,):
        pass

    tear = "#5bb8f0"

    def drop(x, y, q):
        m_ = P.m(lambda d: (d.polygon([(x, y - q * 1.8), (x - q * .95, y - q * .2), (x + q * .95, y - q * .2)], fill=255),
                            d.ellipse((x - q, y - q, x + q, y + q), fill=255)))
        P.part(m_, tear, ow=S["ow"] * .6, hi=.4, lo=.2, light=(x - q * .4, y - q * .5), rad=q * 2.2, spec=True, cel=False)
    if st in (2, 3):
        drop(cx + r * .82, cy - r * .18, r * .10)
        if st == 3:
            drop(cx - r * .86, cy + r * .02, r * .085)
    if st == 4:
        for sgn in (-1, 1):
            ex = cx + sgn * r * .37
            tm = P.m(lambda d: d.rounded_rectangle((ex - r * .065, ey + r * .06, ex + r * .065, cy + r * .98), radius=int(r * .065), fill=255))
            P.part(tm, tear, ow=S["ow"] * .6, hi=.35, lo=.2, cel=False)
        drop(cx + r * .98, cy + r * .44, r * .09)
        drop(cx - r * 1.0, cy + r * .34, r * .09)
    if st == 5:
        puffs = [(cx + sgn * r * fx, cy + r * fy, r * fr_) for sgn in (-1, 1)
                 for fx, fy, fr_ in ((1.02, .14, .12), (1.12, -.04, .15), (1.22, -.26, .16), (1.22, -.52, .15), (1.30, -.76, .13))]
        sm = P.m(lambda d: [d.ellipse((x - q, y - q, x + q, y + q), fill=255) for x, y, q in puffs])
        P.part(sm, "#f4f6f8", light=(cx, cy - r), rad=r * 2.2, hi=.3, lo=.3)
    if weather == "hot":   # sun in the top-left corner, red cheeks, sweat
        sx, sy, sr = cx - r * 1.18, cy - r * 1.46, r * .21
        d = ImageDraw.Draw(P.im)
        for a_ in range(8):
            ang = a_ * math.pi / 4 + math.pi / 8
            d.line((sx + sr * 1.35 * math.cos(ang), sy + sr * 1.35 * math.sin(ang), sx + sr * 1.85 * math.cos(ang),
                    sy + sr * 1.85 * math.sin(ang)), fill=(255, 179, 0), width=int(r * .055))
        P.part(P.ell((sx - sr, sy - sr, sx + sr, sy + sr)), "#ffc83d", light=(sx - sr * .4, sy - sr * .4), rad=sr * 2, hi=.4, lo=.15, spec=True)
        for sgn in (-1, 1):
            bx, by_ = cx + sgn * r * .60, cy + r * .40
            P.solid(P.ell((bx - r * .17, by_ - r * .10, bx + r * .17, by_ + r * .10)).filter(ImageFilter.GaussianBlur(r * .04)), hx("#f2584a"), .7)
        drop(cx + r * .80, cy - r * .06, r * .09)
        drop(cx - r * .84, cy + r * .10, r * .08)
    if wet:   # drips off the hair and chin
        for x_, y_ in ((cx - r * 1.02, cy + r * .30), (cx + r * 1.04, cy + r * .24), (cx - r * .25, cy + r * 1.10), (cx + r * .3, cy + r * 1.06)):
            drop(x_, y_, r * .075)
    return P.fin()


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    for hat in ("santa", "cap"):
        for wx in (None, "hot", "rain", "storm"):
            sheet = Image.new("RGBA", (6 * 300, 300), (250, 248, 240, 255))
            for i in range(6):
                sheet.alpha_composite(draw(i, 300, wx, hat), (i * 300, 0))
            sheet.save(os.path.join(out, f"faces-{hat}-{wx or 'plain'}.png"))


