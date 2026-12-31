"""Pool of 20 light, colourful designs for the Facebook post images.

10 different layouts x 2 colourways. The daily post picks one at random (, never repeating the last 3 layouts);
the Monday weekly post borrows a random style's colours on its own layout.

  python tools/card_styles.py   -> renders every style with today's figures into data/social/styles/
"""
import re
import math
import random
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from face_art import draw as draw_face, santa_season   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "..", "fonts")
NAVY, GREY, LIGHT = "#0f2747", "#4a5a6e", "#6b7a8c"
RATINGS = [("Good", "#2e9e3e"), ("Fair", "#f2c200"), ("Poor", "#f08a00"), ("Bad", "#d62d20"), ("Extremely bad", "#8e0e0e")]
FOOT = "Northern Beaches bus network (Keolis Region 8) · School & charter excluded · Data: TfNSW"
SITE = "nbbuswatch.github.io"

_fonts = {}


def F(size, w="Regular"):
    key = (size, w)
    if key not in _fonts:
        p = os.path.join(FONT_DIR, f"Inter-{w}.otf")
        if os.path.exists(p):
            _fonts[key] = ImageFont.truetype(p, size)
        else:
            dv = f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'' if w in ('Regular', 'Medium') else '-Bold'}.ttf"
            _fonts[key] = ImageFont.truetype(dv, size) if os.path.exists(dv) else ImageFont.load_default(size)
    return _fonts[key]


def FA(size):
    """Anton, tall condensed poster font."""
    key = (size, "anton")
    if key not in _fonts:
        p = os.path.join(FONT_DIR, "Anton-Regular.ttf")
        _fonts[key] = ImageFont.truetype(p, size) if os.path.exists(p) else F(size, "Black")
    return _fonts[key]


def FS(size, bold=True):
    """Newspaper serif."""
    key = (size, "serif", bold)
    if key not in _fonts:
        p = os.path.join(FONT_DIR, f"LiberationSerif-{'Bold' if bold else 'Regular'}.ttf")
        _fonts[key] = ImageFont.truetype(p, size) if os.path.exists(p) else F(size, "Bold" if bold else "Regular")
    return _fonts[key]


def fitf(dr, text, mk, size, maxw, minsize=14):
    while size > minsize and dr.textlength(text, font=mk(size)) > maxw:
        size -= 2
    return mk(size)


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    a, b = rgb(a) if isinstance(a, str) else a, rgb(b) if isinstance(b, str) else b
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def fit(dr, text, w, size, maxw, minsize=14):
    while size > minsize and dr.textlength(text, font=F(size, w)) > maxw:
        size -= 2
    return F(size, w)


# ---------------------------------------------------------------- helpers
def vgrad(im, box, top, bottom):
    x0, y0, x1, y1 = box
    dr = ImageDraw.Draw(im)
    for y in range(y0, y1):
        dr.line((x0, y, x1, y), fill=mix(top, bottom, (y - y0) / max(y1 - y0 - 1, 1)))


def card(im, box, radius=28, fill="white", blur=16, off=7, alpha=50):
    x0, y0, x1, y1 = box
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + off, x1, y1 + off), radius, fill=(15, 39, 71, alpha))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    ImageDraw.Draw(im).rounded_rectangle(box, radius, fill=fill)
    return ImageDraw.Draw(im)


def dial(im, cx, cy, r, score, label, ring="#ffffff", needle=NAVY, sub=GREY, show_name=True):
    """Speedo dial: five-colour arc band with small gaps, slim needle and round pivot (chosen 6 Dec 2026).
    `ring` is kept for callers but no longer draws a backing disc; gaps show the card behind."""
    dr = ImageDraw.Draw(im)
    w = max(8, int(r * .26))
    ro = r + 8
    gap = 1.2
    for i, (_, col) in enumerate(RATINGS):
        dr.arc((cx - ro, cy - ro, cx + ro, cy + ro), 180 + 36 * i + (gap if i else 0), 216 + 36 * i - (gap if i < 4 else 0), fill=col, width=w)
    a = math.radians(180 - score * 36)
    k = max(5, r // 12)
    tip = (cx + (ro - w * .3) * math.cos(a), cy - (ro - w * .3) * math.sin(a))
    dr.line((cx, cy, *tip), fill=needle, width=k)
    dr.ellipse((tip[0] - k / 2, tip[1] - k / 2, tip[0] + k / 2, tip[1] + k / 2), fill=needle)
    p = k * 1.6
    dr.ellipse((cx - p, cy - p, cx + p, cy + p), fill=needle)
    name, col = RATINGS[min(int(score), 4)]
    if show_name:
        dr.text((cx, cy + 30), label.upper(), font=F(22, "SemiBold"), fill=sub, anchor="mm")
        dr.text((cx, cy + 62), name.upper(), font=fit(dr, name.upper(), "ExtraBold", 30, 2 * r + 30), fill=col, anchor="mm")


def ring(dr, cx, cy, r, pct, col, track, width=24):
    box = (cx - r, cy - r, cx + r, cy + r)
    dr.arc(box, 0, 360, fill=track, width=width)
    if pct is not None:
        dr.arc(box, -90, -90 + 360 * pct / 100, fill=col, width=width)


def bar(dr, x, y, wd, h, frac, col, track="#edf0f4"):
    dr.rounded_rectangle((x, y, x + wd, y + h), h // 2, fill=track)
    if frac:
        dr.rounded_rectangle((x, y, x + max(int(wd * min(frac, 1)), h), y + h), h // 2, fill=col)


def bus(dr, x, y, s, body, win, wheel="#222", light="#ffd54f"):
    dr.rounded_rectangle((x, y, x + 2.2 * s, y + s), int(s * .18), fill=body)
    for i in range(4):
        wx = x + .14 * s + i * .5 * s
        dr.rounded_rectangle((wx, y + .14 * s, wx + .4 * s, y + .48 * s), int(s * .06), fill=win)
    if light:
        dr.rectangle((x + 2.2 * s - .22 * s, y + .6 * s, x + 2.2 * s - .05 * s, y + .82 * s), fill=light)
    for wx in (x + .45 * s, x + 1.7 * s):
        dr.ellipse((wx - .17 * s, y + .83 * s, wx + .17 * s, y + 1.17 * s), fill=wheel)


def footer(dr, y, col, strong=None):
    dr.text((70, y), FOOT, font=fit(dr, FOOT, "Regular", 24, 940), fill=col)
    dr.text((70, y + 36), SITE, font=F(26, "Bold"), fill=strong or col)


def stamp_ref(im, ref, col=NAVY, where="top"):
    """Receipt stamp on every posted image: a small outlined 'REF BW-031226-D' tag.
    top = top-right corner (above the ticket/story card); bottom = bottom-right, beside the site link."""
    if not ref:
        return im
    dr = ImageDraw.Draw(im)
    txt = "REF " + ref
    f = F(24 if where == "top" else 20, "Bold")
    w = dr.textlength(txt, font=f) + (36 if where == "top" else 28)
    h = 40 if where == "top" else 32
    x1 = im.width - (90 if im.width == im.height else 70)
    y0 = 24 if where == "top" else im.height - h - 14
    if where == "bottom":
        x1 = im.width - 60
    dr.rounded_rectangle((x1 - w, y0, x1, y0 + h), h // 2, outline=col, width=2)
    dr.text((x1 - w / 2, y0 + h / 2), txt, font=f, fill=col, anchor="mm")
    return im


# ---------------------------------------------------------------- layouts
# D = dict from post_social.card_data(): when, at, cxl, sched, cxl_pct, on_pct (None if too few), obs,
# am/pm (pct str, cancelled), worst (route, n) or None, wk_cxl, wk_pct, wk_on, score, rating, rcol


def L_beach(D, t):
    im = Image.new("RGBA", (1080, 1080), t["bg"])
    vgrad(im, (0, 0, 1080, 330), t["h1"], t["h2"])
    dr = ImageDraw.Draw(im)
    dr.polygon([(x, 300 + 22 * math.sin(x / 1080 * 3 * math.pi)) for x in range(0, 1081, 10)] + [(1080, 1080), (0, 1080)], fill=t["bg"])
    dr.text((70, 62), "Northern Beaches buses", font=F(54, "ExtraBold"), fill="white")
    dr.text((70, 134), f"{D['when']} · as at {D['at']}", font=F(32, "Medium"), fill=mix("#ffffff", t["h2"], .12))
    dr.rounded_rectangle((70, 192, 340, 240), 24, fill=t["pill"])
    dr.text((205, 216), "Today's bus report", font=F(24, "SemiBold"), fill="white", anchor="mm")
    card(im, (790, 50, 1030, 240), 30, alpha=45)
    dial(im, 910, 158, 82, D["score"], "Today")
    dr = card(im, (60, 330, 1020, 620))
    dr.text((100, 365), "CANCELLED TODAY", font=F(26, "Bold"), fill=t["label"])
    dr.text((95, 400), f"{D['cxl']:,}", font=fit(dr, f"{D['cxl']:,}", "Black", 150, 560), fill=t["hero"])
    dr.text((100, 565), f"{D['cxl_pct']} trips cancelled", font=F(32, "SemiBold"), fill=GREY)
    ring(dr, 860, 475, 100, D["on_pct"], t["ring"], mix(t["ring"], "#ffffff", .85), 26)
    dr.text((860, 462), f"{D['on_pct']:.0f}%" if D["on_pct"] is not None else "–", font=F(52, "ExtraBold"), fill=NAVY, anchor="mm")
    dr.text((860, 510), "on time", font=F(26, "SemiBold"), fill=GREY, anchor="mm")
    tiles = [("Morning peak", D["am"][0], f"{D['am'][1]} cancelled", t["a1"]),
             ("Evening peak", D["pm"][0], f"{D['pm'][1]} cancelled", t["a2"]),
             ("Worst route", D["worst"][0] if D["worst"] else "–", f"{D['worst'][1]} cancelled" if D["worst"] else "none", t["hero"])]
    for i, (lab, big, small, col) in enumerate(tiles):
        x = 60 + i * 330
        dr = card(im, (x, 660, x + 300, 880), 26)
        dr.rounded_rectangle((x, 660, x + 300, 672), 6, fill=col)
        dr.text((x + 28, 695), lab, font=F(26, "SemiBold"), fill=GREY)
        dr.text((x + 26, 735), big, font=fit(dr, big, "ExtraBold", 64, 250), fill=NAVY)
        dr.text((x + 28, 825), small, font=F(24), fill=LIGHT)
    wk = f"{D.get('wk_label', 'Last 7 days')}: {D['wk_cxl']:,} cancelled (about {D['wk_pct']} trips)" + (f" · {D['wk_on']} on time" if D["wk_on"] else "")
    dr.text((70, 912), wk, font=fit(dr, wk, "SemiBold", 28, 940), fill=t["label"])
    footer(dr, 970, "#7c8a9a")
    return im


def L_status(D, t):
    rc = D["rcol"]
    soft = t.get("soft")
    ink = mix(rc, "#000000", .25) if soft else "white"
    im = Image.new("RGBA", (1080, 1080), t["bg"])
    dr = ImageDraw.Draw(im)
    dr.rectangle((0, 0, 1080, 470), fill=mix(rc, "#ffffff", .82) if soft else rc)
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    tex = t["tex"]
    if tex == "stripes":
        for x in range(-500, 1100, 90):
            od.polygon([(x, 0), (x + 40, 0), (x + 510, 470), (x + 470, 470)], fill=(255, 255, 255, 16))
    elif tex == "dots":
        for y in range(20, 470, 44):
            for x in range(20 + (y // 44 % 2) * 22, 1080, 44):
                od.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(255, 255, 255, 30))
    elif tex == "waves":
        for k, y0 in enumerate(range(60, 520, 70)):
            od.line([(x, y0 + 14 * math.sin(x / 60 + k)) for x in range(0, 1081, 8)], fill=(255, 255, 255, 28), width=6)
    elif tex == "bus":
        bus(od, 560, 200, 170, (255, 255, 255, 26), (255, 255, 255, 0), (255, 255, 255, 26), None)
    elif tex == "split":
        od.polygon([(620, 0), (1080, 0), (1080, 470), (380, 470)], fill=(255, 255, 255, 22))
    elif tex == "rings":
        for k in range(6):
            r = 120 + k * 90
            od.ellipse((900 - r, 120 - r, 900 + r, 120 + r), outline=rgb(rc) + (40,), width=10)
    od.rectangle((0, 470, 1080, 1080), fill=(0, 0, 0, 0))
    im.alpha_composite(ov)
    dr = ImageDraw.Draw(im)
    bus(dr, 70, 70, 38, ink, mix(rc, "#ffffff", .82) if soft else rc, ink, None)
    dr.text((175, 66), "NORTHERN BEACHES BUS WATCH", font=F(27, "ExtraBold"), fill=ink)
    dr.text((175, 102), f"{D['when']} · as at {D['at']}", font=F(24, "SemiBold"), fill=ink)
    dr.text((70, 165), "Today's service was", font=F(40, "SemiBold"), fill=ink)
    dr.text((66, 325), D["rating"].upper(), font=fit(dr, D["rating"].upper(), "Black", 132, 940), fill=ink, anchor="ls")
    sub = f"{D['cxl']} trips cancelled" + (f" · {D['on_pct']:.0f}% on time" if D["on_pct"] is not None else "")
    dr.text((70, 365), sub, font=F(36, "Bold"), fill=ink)
    card(im, (820, 40, 1020, 190), 26, alpha=45)
    dial(im, 920, 122, 62, D["score"], "Today")
    dr = card(im, (60, 500, 1020, 950), 30)
    dr.text((100, 530), "How today compares", font=F(34, "ExtraBold"), fill=NAVY)
    rows = [("Cancelled today", D["cxl_f"] * 10, D["cxl_pct"], rc),
            (f"Cancelled, {_lc(D.get('wk_label', 'Last 7 days'))}", D["wk_f"] * 10, D["wk_pct"], "#8a96a8"),
            ("On time today", (D["on_pct"] or 0) / 100, f"{D['on_pct']:.1f}%" if D["on_pct"] is not None else "–", "#2e9e3e"),
            (f"On time, {_lc(D.get('wk_label', 'Last 7 days'))}", D["wk_on_f"], D["wk_on"] or "–", "#8a96a8")]
    y = 590
    for lab, frac, val, col in rows:
        dr.text((100, y), lab, font=F(28, "SemiBold"), fill=GREY)
        dr.text((980, y), val, font=F(30, "ExtraBold"), fill=NAVY, anchor="ra")
        bar(dr, 100, y + 42, 880, 22, frac, col)
        y += 76
    if D["worst"]:
        dr.text((100, y + 4), f"Worst route today: {D['worst'][0]} ({D['worst'][1]} cancelled)", font=F(28, "Bold"), fill=rc)
    footer(dr, 975, "#7c8a9a")
    return im


def L_sky(D, t):
    im = Image.new("RGBA", (1080, 1080))
    vgrad(im, (0, 0, 1080, 1080), t["s1"], t["s2"])
    vgrad(im, (0, 0, 1080, 460), t["s1"], mix(t["s1"], t["s2"], .55))
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sx, sy = t.get("sun_at", (990, 40))
    ImageDraw.Draw(glow).ellipse((sx - 160, sy - 160, sx + 160, sy + 160), fill=rgb(t["sun"]) + (150,))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(40)))
    dr = ImageDraw.Draw(im)
    dr.ellipse((sx - 90, sy - 90, sx + 90, sy + 90), fill=t["sun"])
    dr.polygon([(x, 395 + 10 * math.sin(x / 70)) for x in range(0, 1081, 10)] + [(1080, 460), (0, 460)], fill=t["sea"])
    dr.rectangle((0, 455, 1080, 480), fill=t["sand"])
    bus(dr, 640, 360, 90, t["bus"], "#e8f3ff")
    dr.text((70, 70), "Northern Beaches", font=F(64, "Black"), fill=NAVY)
    dr.text((70, 145), "bus report", font=F(64, "Black"), fill=t["t2"])
    dr.text((70, 240), f"{D['when']}\nas at {D['at']}", font=F(30, "SemiBold"), fill=NAVY, spacing=8)
    cw = dr.textlength(f"Service: {D['rating']}", font=F(30, "ExtraBold"))
    dr.rounded_rectangle((70, 340, 160 + cw, 400), 30, fill="white")
    dr.ellipse((88, 354, 120, 386), fill=D["rcol"])
    dr.text((135, 370), f"Service: {D['rating']}", font=F(30, "ExtraBold"), fill=NAVY, anchor="lm")
    cards = [("Cancelled today", f"{D['cxl']:,}", f"{D['cxl_pct']} trips", "#e8604c"),
             ("On time today", f"{D['on_pct']:.0f}%" if D["on_pct"] is not None else "–", f"of {D['obs']:,} tracked", "#2e9e3e"),
             (D.get("wk_label", "Last 7 days"), f"{D['wk_cxl']:,}", f"cancelled (about {D['wk_pct']} trips)", t["bus"]),
             ("Worst route", D["worst"][0] if D["worst"] else "–", f"{D['worst'][1]} cancelled today" if D["worst"] else "none today", "#e07b00")]
    for i, (lab, big, small, col) in enumerate(cards):
        x, y = 60 + (i % 2) * 490, 520 + (i // 2) * 210
        dr = card(im, (x, y, x + 470, y + 185), 28, alpha=40)
        dr.ellipse((x + 30, y + 32, x + 50, y + 52), fill=col)
        dr.text((x + 62, y + 42), lab, font=F(28, "Bold"), fill=GREY, anchor="lm")
        dr.text((x + 28, y + 70), big, font=fit(dr, big, "Black", 72, 410), fill=col)
        dr.text((x + 30, y + 150), small, font=F(24, "SemiBold"), fill=LIGHT)
    footer(dr, 960, "#5b6b80")
    return im


def L_bigdial(D, t):
    im = Image.new("RGBA", (1080, 1080), t["bg"])
    dr = ImageDraw.Draw(im)
    # soft blobs
    bl = Image.new("RGBA", im.size, rgb(t["bg"]) + (255,))
    bd = ImageDraw.Draw(bl)
    bd.ellipse((-200, -220, 420, 360), fill=rgb(t["blob1"]) + (255,))
    bd.ellipse((760, 260, 1300, 800), fill=rgb(t["blob2"]) + (255,))
    im.alpha_composite(bl.filter(ImageFilter.GaussianBlur(60)))
    dr = ImageDraw.Draw(im)
    dr.text((540, 70), "NORTHERN BEACHES BUS WATCH", font=F(30, "ExtraBold"), fill=t["acc"], anchor="mm")
    dr.text((540, 112), f"{D['when']} · as at {D['at']}", font=F(28, "SemiBold"), fill=GREY, anchor="mm")
    dr = card(im, (190, 160, 890, 560), 40, alpha=40)
    dial(im, 540, 395, 200, D["score"], "", show_name=False)
    dr = ImageDraw.Draw(im)
    dr.text((540, 470), "TODAY'S SERVICE", font=F(26, "Bold"), fill=GREY, anchor="mm")
    dr.text((540, 518), D["rating"].upper(), font=fit(dr, D["rating"].upper(), "Black", 56, 640), fill=D["rcol"], anchor="mm")
    chips = [(f"{D['cxl']:,}", "cancelled", D["cxl_pct"] + " trips"),
             (f"{D['on_pct']:.0f}%" if D["on_pct"] is not None else "–", "on time", f"{D['obs']:,} tracked"),
             (D["worst"][0] if D["worst"] else "–", "worst route", f"{D['worst'][1]} cancelled" if D["worst"] else "none")]
    for i, (big, lab, small) in enumerate(chips):
        x = 60 + i * 330
        dr = card(im, (x, 600, x + 300, 820), 30, alpha=40)
        dr.text((x + 150, 670), big, font=fit(dr, big, "Black", 76, 260), fill=t["acc"], anchor="mm")
        dr.text((x + 150, 740), lab, font=F(30, "Bold"), fill=NAVY, anchor="mm")
        dr.text((x + 150, 782), small, font=F(24), fill=LIGHT, anchor="mm")
    dr.rounded_rectangle((60, 850, 1020, 920), 35, fill=t["acc"])
    wk = f"{D.get('wk_label', 'Last 7 days')}: {D['wk_cxl']:,} cancelled (about {D['wk_pct']} trips)" + (f" · {D['wk_on']} on time" if D["wk_on"] else "")
    dr.text((540, 885), wk, font=fit(dr, wk, "Bold", 30, 900), fill="white", anchor="mm")
    footer(dr, 960, "#6b7a8c", NAVY)
    return im


def _lc(s):
    """'Last 7 days (28 Nov – 4 Dec)' -> 'last 7 days (28 Nov – 4 Dec)': lower-case the first letter only."""
    return s[:1].lower() + s[1:]


def _split(lab):
    """'LAST 7 DAYS (27 NOV – 3 DEC)' -> ('LAST 7 DAYS', '27 Nov – 3 Dec'): the range goes small under the label."""
    if " (" in lab and lab.endswith(")"):
        main, rng = lab[:-1].split(" (", 1)
        return main, rng.title().replace("Days", "days").replace("Day", "day")
    return lab, ""


def _short(D):
    """'27 Nov – 3 Dec' for the 7-day figure (or 'since 27 Nov')."""
    main, rng = _split(D.get("wk_label", "Last 7 days"))
    return rng if main.startswith("Last") else _lc(main)


def _stats(D):
    on = f"{D['on_pct']:.0f}%" if D["on_pct"] is not None else "–"
    wr = D["worst"][0] if D["worst"] else "–"
    wn = f"{D['worst'][1]} cancelled" if D["worst"] else "none today"
    return on, wr, wn


def L_ticket(D, t):
    on, wr, wn = _stats(D)
    im = Image.new("RGBA", (1080, 1080), t["bg"])
    dr = ImageDraw.Draw(im)
    for y in range(0, 1080, 60):   # subtle diagonal pattern
        dr.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
    for y in range(0, 1080, 60):
        dr.line((1080 - y, 1080, 1080, 1080 - y), fill=mix(t["bg"], "#ffffff", .35), width=14)
    x0, y0, x1, y1 = 90, 80, 990, 1000
    card(im, (x0, y0, x1, y1), 34, t["paper"], 20, 10, 60)
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((x0, y0, x1, y0 + 120), 34, fill=t["acc"])
    dr.rectangle((x0, y0 + 60, x1, y0 + 120), fill=t["acc"])
    bus(dr, x0 + 45, y0 + 38, 30, "white", t["acc"], "white", None)
    head = "NORTHERN BEACHES BUSES"   # (running "No. 009" dropped 5 Dec 2026: the receipt ref row identifies each ticket)
    dr.text((x0 + 130, y0 + 60), head, font=fit(dr, head, "Black", 36, x1 - 40 - x0 - 130),
            fill="white", anchor="lm")
    rows = [("DAY & TIME", f"{D['when']} · {D['at']}"), ("SERVICE", D["rating"].upper()),
            ("TRIPS CANCELLED", f"{D['cxl']:,}  ({D['cxl_pct']} trips)"), ("ON TIME", on), ("WORST ROUTE", f"{wr}  ({wn})"),
            (D.get("wk_label", "Last 7 days").upper(), f"{D['wk_cxl']:,} cancelled (about {D['wk_pct']} trips)")]
    if D.get("ref"):
        rows.append(("REF", D["ref"]))
    vs = D.get("vs")
    if vs:
        rows.insert(4, (vs[0], vs[1]))
    step = 72 if len(rows) <= 7 else 64
    y = y0 + 160 if len(rows) <= 7 else y0 + 150
    for lab, val in rows:
        col = D["rcol"] if lab == "SERVICE" else vs[2] if vs and lab == vs[0] else t["muted"] if lab == "REF" else NAVY
        lab, rng = _split(lab)
        dr.text((x0 + 60, y - (10 if rng else 0)), lab, font=F(24, "Bold"), fill=t["muted"])
        if rng:
            dr.text((x0 + 60, y + 20), rng, font=F(20, "SemiBold"), fill=t["muted"])
        room = min(560, x1 - 60 - (x0 + 60 + dr.textlength(lab, font=F(24, "Bold"))) - 30)
        dr.text((x1 - 60, y - 6), val, font=fit(dr, val, "ExtraBold", 36, room), fill=col, anchor="ra")
        y += step
        dr.line((x0 + 60, y - 20, x1 - 60, y - 20), fill=mix(t["paper"], "#000000", .08), width=2)
    # perforation + notches
    py = 760
    for x in range(x0 + 30, x1 - 20, 28):
        dr.line((x, py, x + 14, py), fill=t["muted"], width=3)
    dr.ellipse((x0 - 30, py - 30, x0 + 30, py + 30), fill=t["bg"])
    dr.ellipse((x1 - 30, py - 30, x1 + 30, py + 30), fill=t["bg"])
    dial(im, x0 + 190, py + 130, 85, D["score"], "Today", ring=t["paper"])
    dr = ImageDraw.Draw(im)
    import random
    rnd = random.Random(D["when"])
    bx = x0 + 420
    while bx < x1 - 70:
        wdt = rnd.choice((3, 5, 8))
        dr.rectangle((bx, py + 50, bx + wdt, py + 160), fill=NAVY)
        bx += wdt + rnd.choice((4, 6, 9))
    dr.text(((x0 + 420 + x1 - 70) / 2, py + 192), SITE, font=F(26, "Bold"), fill=NAVY, anchor="mm")
    dr.text((540, 1040), FOOT, font=fit(dr, FOOT, "SemiBold", 22, 1000), fill=t["foot"], anchor="mm")
    return im


def L_paper(D, t):
    on, wr, wn = _stats(D)
    im = Image.new("RGBA", (1080, 1080), t["bg"])
    dr = ImageDraw.Draw(im)
    dr.text((540, 85), "Northern Beaches Bus Watch", font=fitf(dr, "Northern Beaches Bus Watch", FS, 70, 960), fill=NAVY, anchor="mm")
    dr.line((60, 140, 1020, 140), fill=NAVY, width=4)
    dr.line((60, 148, 1020, 148), fill=NAVY, width=1)
    dr.text((60, 170), D["when"].upper(), font=F(22, "Bold"), fill=GREY)
    dr.text((1020, 170), f"LATE EDITION · {D['at'].upper()}", font=F(22, "Bold"), fill=GREY, anchor="ra")
    dr.line((60, 205, 1020, 205), fill=NAVY, width=1)
    dr.text((60, 235), "BUSES", font=F(26, "ExtraBold"), fill=t["acc"])
    noun = "bus trip" if D["cxl"] == 1 else "bus trips"
    head = f"{D['cxl']:,} {noun} cancelled"
    dr.text((60, 275), head, font=fitf(dr, head, FS, 104, 960), fill=NAVY)
    sub = f"Service rated {D['rating'].lower()} across the Northern Beaches today"
    dr.text((60, 410), sub, font=fitf(dr, sub, lambda z: FS(z, False), 40, 960), fill=GREY)
    dr.line((60, 480, 1020, 480), fill=NAVY, width=2)
    # left column: by the numbers
    dr.text((60, 505), "BY THE NUMBERS", font=F(24, "ExtraBold"), fill=t["acc"])
    items = [(D["cxl_pct"], "trips cancelled"), (on, "of tracked buses on time"),
             (D["am"][0], "morning-peak trips cancelled"), (D["pm"][0], "evening-peak trips cancelled"),
             (f"{D['wk_cxl']:,}", f"cancelled {_short(D)} (1 in {D['wk_pct'][5:]} trips)" if D['wk_pct'].startswith('1 in ') else f"cancelled {_short(D)}")]
    y = 550
    for big, txt in items:
        dr.text((60, y), big, font=FS(46), fill=NAVY)
        dr.text((250, y + 14), txt, font=fit(dr, txt, "Medium", 26, 330), fill=GREY)
        y += 74
    dr.line((610, 500, 610, 910), fill=mix(t["bg"], "#000000", .25), width=1)
    # right column
    dr.text((640, 505), "TODAY'S RATING", font=F(24, "ExtraBold"), fill=t["acc"])
    dial(im, 830, 680, 120, D["score"], "Today", ring=t["bg"])
    dr = ImageDraw.Draw(im)
    dr.text((640, 790), "WORST ROUTE", font=F(24, "ExtraBold"), fill=t["acc"])
    dr.text((640, 825), wr, font=FS(64), fill=NAVY)
    dr.text((640 + dr.textlength(wr, font=FS(64)) + 20, 852), wn, font=F(26, "Medium"), fill=GREY)
    dr.line((60, 930, 1020, 930), fill=NAVY, width=2)
    footer(dr, 955, GREY, NAVY)
    return im


def L_poster(D, t):
    on, wr, wn = _stats(D)
    im = Image.new("RGBA", (1080, 1080), t["bg"])
    dr = ImageDraw.Draw(im)
    dr.ellipse((700, -200, 1300, 400), fill=mix(t["bg"], "#ffffff", .3))
    dr.ellipse((-250, 700, 350, 1300), fill=mix(t["bg"], t["ink"], .08))
    dr.text((70, 70), "TODAY ON THE", font=F(40, "Black"), fill=t["ink"])
    dr.text((70, 118), "NORTHERN BEACHES", font=F(40, "Black"), fill=t["ink"])
    dr.text((70, 175), f"{D['when']} · as at {D['at']}", font=F(26, "SemiBold"), fill=t["ink"])
    card(im, (800, 50, 1020, 215), 28, alpha=40)
    dial(im, 910, 140, 70, D["score"], "Today")
    dr = ImageDraw.Draw(im)
    num = f"{D['cxl']:,}"
    dr.text((60, 640), num, font=fitf(dr, num, FA, 470, 960), fill=t["ink"], anchor="ls")
    dr.text((70, 650), "BUS TRIPS CANCELLED", font=FA(92), fill=t["hot"])
    pills = [f"{D['cxl_pct']} trips cancelled", f"{on} on time", f"Worst: {wr}"]
    x = 70
    for ptxt in pills:
        w_ = dr.textlength(ptxt, font=F(32, "ExtraBold")) + 60
        dr.rounded_rectangle((x, 800, x + w_, 870), 35, fill=t["ink"])
        dr.text((x + w_ / 2, 835), ptxt, font=F(32, "ExtraBold"), fill=t["bg"], anchor="mm")
        x += w_ + 20
    wk = f"{D.get('wk_label', 'Last 7 days')}: {D['wk_cxl']:,} cancelled (about {D['wk_pct']} trips)"
    dr.text((70, 900), wk, font=fit(dr, wk, "Bold", 30, 940), fill=t["ink"])
    footer(dr, 965, mix(t["ink"], t["bg"], .3), t["ink"])
    return im


def _pctv(v):
    """Percent value from '1 in 22', 'none' or '4.6%' (for bar lengths)."""
    v = (v or "").strip()
    if v.startswith("1 in "):
        return 100 / float(v[5:].replace(",", ""))
    try:
        return float(v.rstrip("%"))
    except ValueError:
        return 0


def L_donut(D, t):
    on, wr, wn = _stats(D)
    im = Image.new("RGBA", (1080, 1080), t["bg"])
    dr = ImageDraw.Draw(im)
    dr.text((70, 65), "Where did today's", font=F(50, "ExtraBold"), fill=NAVY)
    dr.text((70, 125), "buses go?", font=F(50, "ExtraBold"), fill=t["acc"])
    sub = f"Northern Beaches · {D['when']} · as at {D['at']}"
    dr.text((70, 200), sub, font=fit(dr, sub, "SemiBold", 26, 720), fill=GREY)
    card(im, (810, 50, 1020, 210), 28, alpha=40)
    dial(im, 915, 135, 66, D["score"], "Today")
    dr = card(im, (60, 260, 1020, 700), 34)
    cx, cy, r = 280, 480, 160
    ran = 1 - D["cxl_f"]
    dr.pieslice((cx - r, cy - r, cx + r, cy + r), -90, -90 + 360 * ran, fill=t["acc"])
    dr.pieslice((cx - r, cy - r, cx + r, cy + r), -90 + 360 * ran, 270, fill=t["hot"])
    dr.ellipse((cx - 100, cy - 100, cx + 100, cy + 100), fill="white")
    dr.text((cx, cy - 18), D["cxl_pct"], font=F(52, "Black"), fill=t["hot"], anchor="mm")
    dr.text((cx, cy + 30), "cancelled", font=F(26, "SemiBold"), fill=GREY, anchor="mm")
    lx = 510
    y = 320
    for col, big, lab in ((t["acc"], f"{D['sched'] - D['cxl']:,}", "trips ran"), (t["hot"], f"{D['cxl']:,}", "trips cancelled"),
                          ("#2e9e3e", on, "buses on time")):
        dr.rounded_rectangle((lx, y + 14, lx + 34, y + 48), 9, fill=col)
        dr.text((lx + 56, y), big, font=F(56, "Black"), fill=NAVY)
        dr.text((lx + 60, y + 70), lab, font=F(26, "SemiBold"), fill=GREY)
        y += 120
    dr = card(im, (60, 730, 1020, 935), 34)
    dr.text((100, 760), "Cancelled by time of day", font=F(30, "ExtraBold"), fill=NAVY)
    for i, (lab, (pv, n_)) in enumerate((("Morning peak", D["am"]), ("Evening peak", D["pm"]))):
        y = 815 + i * 56
        frac = _pctv(pv) / 10
        dr.text((100, y), lab, font=F(26, "SemiBold"), fill=GREY)
        bar(dr, 330, y + 4, 520, 26, frac, t["hot"], mix(t["hot"], "#ffffff", .85))
        dr.text((990, y), pv, font=F(28, "ExtraBold"), fill=NAVY, anchor="ra")
    footer(dr, 960, "#7c8a9a", NAVY)
    return im


def L_route(D, t):
    on, wr, wn = _stats(D)
    im = Image.new("RGBA", (1080, 1080), t["bg"])
    dr = ImageDraw.Draw(im)
    dr.rectangle((0, 0, 1080, 210), fill=t["line"])
    bus(dr, 70, 60, 46, "white", t["line"], "white", None)
    dr.text((200, 58), "Northern Beaches buses", font=fit(dr, "Northern Beaches buses", "Black", 54, 570), fill="white")
    sub = f"{D['when']} · as at {D['at']}"
    dr.text((200, 128), sub, font=fit(dr, sub, "SemiBold", 28, 570), fill="white")
    stops = [("Morning peak", f"{D['am'][0]} trips cancelled", f"{D['am'][1]} trip{'' if D['am'][1] == 1 else 's'} cancelled"),
             ("Evening peak", f"{D['pm'][0]} trips cancelled", f"{D['pm'][1]} trip{'' if D['pm'][1] == 1 else 's'} cancelled"),
             ("All day", f"{D['cxl']:,} cancelled", f"{D['cxl_pct']} trips · {on} on time"),
             ("Worst route", wr, wn),
             (D.get("wk_label", "Last 7 days"), f"{D['wk_cxl']:,} cancelled", D["wk_pct"] + " trips" + (f" · {D['wk_on']} on time" if D["wk_on"] else ""))]
    lx = 130
    dr.line((lx, 230, lx, 940), fill=t["line"], width=18)
    y = 250
    for i, (lab, big, small) in enumerate(stops):
        dr.ellipse((lx - 26, y + 40, lx + 26, y + 92), fill="white", outline=t["line"], width=10)
        dr = card(im, (200, y, 1020, y + 128), 24, alpha=35)
        dr.text((235, y + 22), lab.upper(), font=F(24, "ExtraBold"), fill=t["line"])
        dr.text((235, y + 56), big, font=fit(dr, big, "Black", 48, 420), fill=NAVY)
        dr.text((990, y + 76), small, font=fit(dr, small, "SemiBold", 26, 330), fill=GREY, anchor="ra")
        y += 140
    card(im, (800, 20, 1040, 190), 28, alpha=30)
    dial(im, 920, 108, 74, D["score"], "Today")
    dr = ImageDraw.Draw(im)
    footer(dr, 962, "#7c8a9a", NAVY)
    return im


def L_bento(D, t):
    on, wr, wn = _stats(D)
    im = Image.new("RGBA", (1080, 1080), t["bg"])
    dr = ImageDraw.Draw(im)
    dr.text((60, 55), "Northern Beaches buses", font=F(50, "Black"), fill=NAVY)
    dr.text((60, 122), f"{D['when']} · as at {D['at']}", font=F(28, "SemiBold"), fill=GREY)
    c = t["tiles"]
    g = 20
    # big tile: cancelled
    dr.rounded_rectangle((60, 190, 600, 560), 36, fill=c[0])
    dr.text((95, 225), "Cancelled today", font=F(32, "Bold"), fill=NAVY)
    num = f"{D['cxl']:,}"
    dr.text((90, 270), num, font=fit(dr, num, "Black", 190, 480), fill=NAVY)
    dr.text((95, 500), f"{D['cxl_pct']} trips cancelled", font=F(30, "SemiBold"), fill=NAVY)
    # dial tile
    dr.rounded_rectangle((620, 190, 1020, 560), 36, fill=c[1])
    dial(im, 820, 400, 140, D["score"], "Today's service", ring=c[1])
    dr = ImageDraw.Draw(im)
    tiles = [(60, 580, 380, 820, c[2], "On time", on), (400, 580, 720, 820, c[3], "Worst route", wr),
             (740, 580, 1020, 820, c[4], "AM peak", D["am"][0])]
    for x0, y0, x1, y1, col, lab, big in tiles:
        dr.rounded_rectangle((x0, y0, x1, y1), 36, fill=col)
        dr.text((x0 + 32, y0 + 30), lab, font=F(30, "Bold"), fill=NAVY)
        dr.text((x0 + 28, y0 + 85), big, font=fit(dr, big, "Black", 96, x1 - x0 - 60), fill=NAVY)
    dr.rounded_rectangle((60, 840, 1020, 930), 36, fill=c[5])
    wk = f"{D.get('wk_label', 'Last 7 days')}: {D['wk_cxl']:,} cancelled (about {D['wk_pct']} trips)" + (f" · {D['wk_on']} on time" if D["wk_on"] else "")
    dr.text((540, 885), wk, font=fit(dr, wk, "ExtraBold", 32, 900), fill=NAVY, anchor="mm")
    footer(dr, 955, "#6b7a8c", NAVY)
    return im


# ---------------------------------------------------------------- themes
BEACH = [
    dict(name="Ocean", h1="#0e7c86", h2="#36b5c1", bg="#fff8ee", hero="#ef6f5e", ring="#2fb5a3", label="#0e7c86", pill="#0b5f67", a1="#f4a340", a2="#6c7ae0"),
    dict(name="Jacaranda", h1="#6f4fc0", h2="#b39ae8", bg="#f8f5fd", hero="#e0567a", ring="#7b5cc7", label="#6a4bb5", pill="#55399b", a1="#f4a340", a2="#2fb5a3"),
]
STATUS = [dict(name="Bold", tex="stripes", bg="#f4f6f9"), dict(name="Soft", tex="rings", bg="#ffffff", soft=True)]
SKY = [
    dict(name="Midday", s1="#78c4ff", s2="#f0f8ff", sun="#ffd54f", sea="#3aa0d8", sand="#f3dfb4", bus="#1d4f91", t2="white"),
    dict(name="Golden hour", s1="#ff9a6b", s2="#fff0e4", sun="#fff1a8", sea="#4b7fc0", sand="#f0cf9e", bus="#1d4f91", t2="white", sun_at=(980, 330)),
]
DIAL = [
    dict(name="Mint", bg="#eefaf4", blob1="#bdf0d6", blob2="#cdebff", acc="#1f8a5b"),
    dict(name="Peach", bg="#fff4ec", blob1="#ffd2b8", blob2="#ffe7a8", acc="#d4572b"),
]
TICKET = [
    dict(name="Opal blue", bg="#cfe4ff", paper="#fffdf7", acc="#1f5fbf", muted="#7c8a9a", foot="#2a4a7a"),
    dict(name="Retro orange", bg="#ffd9b8", paper="#fffaf2", acc="#e0621f", muted="#8a7a6a", foot="#7a3a12"),
]
PAPER = [dict(name="Newsprint", bg="#f6f1e7", acc="#c0392b"), dict(name="Salmon", bg="#fdeee0", acc="#1f5fbf")]
POSTER = [dict(name="Sunshine", bg="#ffd23f", ink="#0f2747", hot="#d6455d"),
          dict(name="Aqua", bg="#7fe3d6", ink="#0f2747", hot="#c43e6b")]
DONUT = [dict(name="Lilac", bg="#f3effd", acc="#6f4fc0", hot="#ef6f5e"), dict(name="Seafoam", bg="#ecf8f5", acc="#1a9a8a", hot="#f08a3a")]
ROUTE = [dict(name="Teal line", bg="#f2f8f8", line="#0e8f8a", acc="#0e8f8a"), dict(name="Orange line", bg="#fff7f0", line="#ea6a1f", acc="#ea6a1f")]
BENTO = [
    dict(name="Pastels", bg="#fbfaf7", acc="#6c7ae0", tiles=["#ffd6cc", "#ffffff", "#cdeccf", "#d8d4fb", "#ffeaa6", "#cfe8ff"]),
    dict(name="Beach hues", bg="#f4fbfb", acc="#0e7c86", tiles=["#bfeee9", "#ffffff", "#ffe0b8", "#ffd0dc", "#d6ecff", "#f9f1c8"]),
]
LAYOUTS = [("Beach", L_beach, BEACH), ("Ticket", L_ticket, TICKET), ("Sky", L_sky, SKY), ("Poster", L_poster, POSTER),
           ("Status", L_status, STATUS), ("Donut", L_donut, DONUT), ("Newspaper", L_paper, PAPER), ("Bento", L_bento, BENTO),
           ("Big dial", L_bigdial, DIAL), ("Route", L_route, ROUTE)]
# 10 layouts x 2 colourways, interleaved so the layout changes every day and each repeats only every 10 days
POOL = [(f"{ln} · {th['name']}", fn, th) for i in range(2) for ln, fn, themes in LAYOUTS for th in [themes[i]]]


LAST = os.path.join(HERE, "..", "data", "social", "last_style.json")


def _recent():
    try:
        import json
        with open(LAST) as fh:
            return json.load(fh)
    except Exception:
        return []


def pick(date=None):
    """Random style for each post. Skips the layouts used in the last 3 posts so it never looks repetitive."""
    import random
    recent = _recent()
    avoid = {n.split(" · ")[0] for n in recent[-3:]}
    choices = [p for p in POOL if p[0].split(" · ")[0] not in avoid] or POOL
    return random.choice(choices)


def _remember(name):
    import json
    keep = (_recent() + [name])[-10:]
    try:
        os.makedirs(os.path.dirname(LAST), exist_ok=True)
        with open(LAST, "w") as fh:
            json.dump(keep, fh)
    except OSError:
        pass


DAILY = 1   # POOL index of the fixed daily look: Ticket · Opal blue (set to None to go back to random)


def draw_daily(D, path, date=None, index=None):
    if index is None and DAILY is not None:
        index = DAILY
    name, fn, theme = POOL[index] if index is not None else pick()
    im = fn(D, theme)
    if fn is not L_ticket:   # the ticket carries its ref inside, as a row
        stamp_ref(im, D.get("ref"), "#5b6b80", "bottom")
    im.convert("RGB").save(path, "PNG", optimize=True)
    if index is None:
        _remember(name)
    return name


# ---------------------------------------------------------------- weekly (Monday) layout, uses a random style's colours
def colours_for(date=None):
    name, fn, t = pick()
    _remember(name)
    if fn is L_beach:
        return t["h1"], t["h2"], t["bg"], t["hero"]
    if fn is L_sky:
        return mix(t["s1"], t["bus"], .35), t["s1"], "#f5f8fc", "#e8604c"
    if fn is L_poster:
        return mix(t["bg"], t["ink"], .25), t["bg"], "#fbfaf6", t["hot"]
    if "line" in t:
        return t["line"], mix(t["line"], "#ffffff", .4), t["bg"], t["line"]
    if "acc" in t:
        return t["acc"], mix(t["acc"], "#ffffff", .45), t["bg"] if fn is not L_ticket else "#f5f8fc", t.get("hot", "#e8604c")
    return "#1f5fbf", "#4f9be8", t["bg"], "#e8604c"


WK = dict(bg="#eef7f6", h1="#0b5d66", h2="#14a3a3", acc="#0e7c86", hot="#ef6a4c", muted="#5f7380")


def _band(f):
    """Rating colour for a cancellation fraction (1/3/6/10% bands)."""
    for i, lim in enumerate((.01, .03, .06, .10)):
        if f < lim:
            return RATINGS[i][1]
    return RATINGS[4][1]


def draw_weekly(W, path, date):
    """Monday week in review: teal 'report card' with a 7-day bar chart. Deliberately unlike the daily ticket."""
    im = weekly_image(W)
    if W.get("ref"):   # top-right, white on the teal header, above the dial card
        dr = ImageDraw.Draw(im)
        txt, f = "REF " + W["ref"], F(18, "Bold")
        w = dr.textlength(txt, font=f) + 28
        dr.rounded_rectangle((1020 - w, 6, 1020, 34), 14, outline="white", width=2)
        dr.text((1020 - w / 2, 20), txt, font=f, fill="white", anchor="mm")
    im.convert("RGB").save(path, "PNG", optimize=True)


def weekly_image(W, a=1.0):
    """The weekly card. a = animation progress 0..1 (bars grow, dial sweeps, numbers count up); 1 = finished."""
    e = 1 - (1 - max(0.0, min(1.0, a))) ** 3
    t, k = W["total"], WK
    im = Image.new("RGBA", (1080, 1080), k["bg"])
    vgrad(im, (0, 0, 1080, 300), k["h1"], k["h2"])
    dr = ImageDraw.Draw(im)
    for i in range(6):   # soft swell lines in the header
        yy = 60 + i * 42
        dr.line([(x, yy + 10 * math.sin(x / 140 + i)) for x in range(0, 1081, 12)], fill=mix(k["h2"], "#ffffff", .18), width=3)
    dr.rounded_rectangle((70, 52, 330, 96), 22, fill="white")
    dr.text((200, 74), "WEEK IN REVIEW", font=F(24, "Black"), fill=k["acc"], anchor="mm")
    dr.text((70, 118), W["when"], font=fit(dr, W["when"], "Black", 64, 640), fill="white")
    dr.text((72, 206), "Keolis Northern Beaches buses", font=F(30, "SemiBold"), fill="white")
    card(im, (800, 46, 1020, 236), 30, alpha=45)
    dial(im, 910, 152, 78, W["score"] * e, "Last week", show_name=False)
    dr = ImageDraw.Draw(im)
    nm, nc = RATINGS[min(int(W["score"]), 4)]   # label always shows the real rating while the needle sweeps
    dr.text((910, 182), "LAST WEEK", font=F(22, "SemiBold"), fill=GREY, anchor="mm")
    dr.text((910, 214), nm.upper(), font=fit(dr, nm.upper(), "ExtraBold", 30, 186), fill=nc, anchor="mm")
    # three stat tiles
    tiles = [("CANCELLED", f"{t['cxl']:,}", k["hot"]), ("TRIPS CANCELLED", W["pct"], NAVY), ("ON TIME", W["on"] or "–", NAVY)]
    for i, (lab, val, col) in enumerate(tiles):
        x0 = 60 + i * 325
        dr = card(im, (x0, 260, x0 + 305, 410), 26, alpha=40)
        dr.text((x0 + 152, 296), lab, font=F(22, "Bold"), fill=k["muted"], anchor="mm")
        dr.text((x0 + 152, 360), val, font=fit(dr, val, "Black", 64, 260), fill=col, anchor="mm")
    # 7 day chart
    dr = card(im, (60, 440, 1020, 760), 28, alpha=40)
    dr.text((95, 470), "Cancelled each day", font=F(28, "ExtraBold"), fill=NAVY)
    days = W.get("days") or []
    top = max([c for _, c, _ in days if c is not None] or [1]) or 1
    bw, gap, base, hmax = 96, 34, 700, 150
    for i, (lab, c, f) in enumerate(days):
        x = 110 + i * (bw + gap)
        if c is None:
            dr.text((x + bw / 2, base - 20), "–", font=F(30, "Bold"), fill=k["muted"], anchor="mm")
        else:
            h = max(int(hmax * c / top * e), 10)
            dr.rounded_rectangle((x, base - h, x + bw, base), 16, fill=_band(f))
            dr.text((x + bw / 2, base - h - 22), str(round(c * e)), font=F(26, "ExtraBold"), fill=NAVY, anchor="mm")
        dr.text((x + bw / 2, base + 30), lab, font=F(24, "Bold"), fill=k["muted"], anchor="mm")
    # bottom: worst routes + trend
    y = 790
    if W["worst"]:
        dr.text((70, y), "Most cancelled routes", font=F(26, "ExtraBold"), fill=k["muted"])
        x = 70
        for rt, c, sc in W["worst"]:
            txt = f"{rt}  ·  {c}"
            w = dr.textlength(txt, font=F(30, "ExtraBold")) + 56
            dr.rounded_rectangle((x, y + 42, x + w, y + 102), 30, fill=k["acc"])
            dr.text((x + w / 2, y + 72), txt, font=F(30, "ExtraBold"), fill="white", anchor="mm")
            x += w + 18
        y += 122
    line = " · ".join(x for x in (W["bad_day"], W["change"]) if x)
    if line:
        dr.text((70, y), line, font=fit(dr, line, "SemiBold", 28, 940), fill=NAVY)
        y += 44
    if W.get("weekend"):
        dr.text((70, y), W["weekend"], font=fit(dr, W["weekend"], "SemiBold", 28, 940), fill=NAVY)
    dr.text((540, 1040), FOOT + " · " + SITE, font=fit(dr, FOOT + " · " + SITE, "SemiBold", 22, 980), fill=k["acc"], anchor="mm")
    return im


def _ffmpeg():
    import shutil
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
    except ImportError:
        import subprocess, sys
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "imageio-ffmpeg"], check=False)
        try:
            import imageio_ffmpeg
        except ImportError:
            return None
    return imageio_ffmpeg.get_ffmpeg_exe()


MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "reel_music.m4a")


MUSIC_DIR = os.path.join(os.path.dirname(MUSIC), "music")
LAST_TRACK = ""   # which backing track the last Reel used (shown in the post log)


def _music_input():
    """ffmpeg input for the Reel's audio. 11 Dec 2026: music back on (owner's request), a random original track
    from assets/music/ each time (made by tools/make_music_pack.py), falling back to the old single track.
    Put a file called assets/music/OFF to go back to silent Reels. 13 Dec 2026 (owner: "easy softish tunes"):
    assets/music/ now holds only the soft pack soft01-08 (tools/make_soft_pack.py); the funk and pop tracks
    are kept in assets/music_off/, out of the pick. Move files back into assets/music/ to use them again."""
    global LAST_TRACK
    if os.path.exists(os.path.join(MUSIC_DIR, "OFF")):
        LAST_TRACK = "silent"
        return ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    try:
        pack = sorted(f for f in os.listdir(MUSIC_DIR) if f.endswith(".m4a"))
    except OSError:
        pack = []
    f = os.path.join(MUSIC_DIR, random.choice(pack)) if pack else MUSIC
    LAST_TRACK = os.path.basename(f)
    return ["-stream_loop", "-1", "-i", f]


# NSW public holidays (nsw.gov.au, checked 7 Dec 2026; Bank Holiday not included). Extend each year.
NSW_HOLIDAYS = {
    "2026-12-25": "CHRISTMAS DAY", "2026-12-26": "BOXING DAY", "2026-12-28": "PUBLIC HOLIDAY",
    "2027-01-01": "NEW YEAR'S DAY", "2027-01-26": "AUSTRALIA DAY", "2027-03-26": "GOOD FRIDAY",
    "2027-03-27": "EASTER SATURDAY", "2027-03-28": "EASTER SUNDAY", "2027-03-29": "EASTER MONDAY",
    "2027-04-25": "ANZAC DAY", "2027-04-26": "PUBLIC HOLIDAY", "2027-06-14": "PUBLIC HOLIDAY",
    "2027-10-04": "PUBLIC HOLIDAY", "2027-12-25": "CHRISTMAS DAY", "2027-12-26": "BOXING DAY",
    "2027-12-27": "PUBLIC HOLIDAY", "2027-12-28": "PUBLIC HOLIDAY",
}


def day_pill(when):
    """Label for the bar pill on daily posts: holiday name, WEEKEND, or None on ordinary weekdays.
    when: 'Saturday 12 December 2026' or 'Saturday 12 Dec 2026' (any trailing text ignored)."""
    import datetime as _dt
    m = re.match(r"\s*\w+\s+(\d{1,2})\s+([A-Za-z]{3})[A-Za-z]*\s+(\d{4})", when or "")
    if not m:
        return None
    try:
        d = _dt.datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %b %Y").date()
    except ValueError:
        return None
    if d.isoformat() in NSW_HOLIDAYS:
        return NSW_HOLIDAYS[d.isoformat()]
    return "WEEKEND" if d.weekday() >= 5 else None


TEAL_TICKET = dict(name="Weekly teal", bg="#cdeeea", paper="#fffdf7", acc="#0e7c86", muted="#6f8590", foot="#0b5d66")
# 12 Dec 2026 (owner's OK): the 7am story gets its own violet colour + a MORNING UPDATE banner, so it can't be
# mistaken for a copy of the 5:30pm daily Reel (blue) while both are showing. Blue = daily/hand-made,
# teal = Monday weekly, violet = 7am story.
MORNING_TICKET = dict(name="Morning violet", bg="#e3dafb", paper="#fffdf7", acc="#6a3fc0", muted="#857a99",
                      foot="#4a2a8a", band="#4b2a99", sun="#ffc83d")


def _sun(d, cx, cy, r, col):
    """Small sunrise sun: disc with 8 rays."""
    for k in range(8):
        a = math.pi * k / 4
        d.line((cx + math.cos(a) * r * 1.35, cy + math.sin(a) * r * 1.35,
                cx + math.cos(a) * r * 1.85, cy + math.sin(a) * r * 1.85), fill=col, width=max(3, int(r * .28)))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)


def _hook_banner(text, col, box, Wd, Hd):
    """Navy banner with the day's hook in big white type (one or two lines), a rating-coloured strip on the
    left. Drawn over the ticket's title and subtitle for the Reel's opening seconds. Returns a full-size RGBA layer."""
    x0, y0, x1, y1 = box
    x0, x1, y0, y1 = x0 + 20, x1 - 20, y0 + 5, y1 - 5
    im = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((x0, y0, x1, y1), 26, fill=NAVY)
    d.rounded_rectangle((x0, y0, x0 + 26, y1), 13, fill=col)
    d.rectangle((x0 + 13, y0, x0 + 26, y1), fill=col)
    maxw = x1 - x0 - 90
    cx, cy = (x0 + 26 + x1) / 2, (y0 + y1) / 2
    for size in (64, 60, 56, 52):   # one line if it fits big
        if d.textlength(text, font=F(size, "Black")) <= maxw:
            d.text((cx, cy), text, font=F(size, "Black"), fill="white", anchor="mm")
            return im
    words = text.split()   # otherwise two balanced lines
    best = min(range(1, len(words)), key=lambda k: abs(len(" ".join(words[:k])) - len(" ".join(words[k:]))), default=1)
    l1, l2 = " ".join(words[:best]), " ".join(words[best:])
    size = 56
    while size > 34 and max(d.textlength(l, font=F(size, "Black")) for l in (l1, l2)) > maxw:
        size -= 2
    gap = size * 0.62
    d.text((cx, cy - gap), l1, font=F(size, "Black"), fill="white", anchor="mm")
    d.text((cx, cy + gap), l2, font=F(size, "Black"), fill="white", anchor="mm")
    return im


HOLD_MULT = 3   # video length = animation x this (11 Dec 2026)


def _standard_reel(S, out_mp4, seconds, fps, still, t):
    """Standard ticket Reel (6 Dec 2026), shared by the daily (Opal blue) and weekly (teal) drops: coloured
    NORTHERN BEACHES BUSES bar, title + subtitle, DAY & TIME (+ PERIOD) rows, a big count that ticks up,
    facts sliding in, REF as the grey last row inside the ticket; site link + source footer below."""
    import subprocess, tempfile
    exe = _ffmpeg()
    if not exe:
        return None
    Wd, Hd = 1080, 1920
    base = Image.new("RGBA", (Wd, Hd), t["bg"])
    bd = ImageDraw.Draw(base)
    for y in range(0, Wd + Hd, 60):
        bd.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
    x0, y0, x1, y1 = 70, 60, 1010, 1690
    card(base, (x0, y0, x1, y1), 36, t["paper"], 22, 10, 60)
    bd = ImageDraw.Draw(base)
    bd.rounded_rectangle((x0, y0, x1, y0 + 120), 36, fill=t["acc"])
    bd.rectangle((x0, y0 + 60, x1, y0 + 120), fill=t["acc"])
    bus(bd, x0 + 45, y0 + 38, 30, "white", t["acc"], "white", None)
    room_head = x1 - 40 - x0 - 130
    if S.get("pill"):   # e.g. WEEK IN REVIEW, white pill at the right of the bar
        pf = F(24, "Black")
        pw = bd.textlength(S["pill"], font=pf) + 36
        bd.rounded_rectangle((x1 - 40 - pw, y0 + 38, x1 - 40, y0 + 82), 22, fill="white")
        bd.text((x1 - 40 - pw / 2, y0 + 60), S["pill"], font=pf, fill=t["acc"], anchor="mm")
        room_head -= pw + 20
    bd.text((x0 + 130, y0 + 60), "NORTHERN BEACHES BUSES", font=fit(bd, "NORTHERN BEACHES BUSES", "Black", 38, room_head),
            fill="white", anchor="lm")
    top = 0
    if S.get("banner"):   # 12 Dec 2026: big band under the bar (7am story: MORNING UPDATE), pushes the rest down
        by0, by1 = y0 + 138, y0 + 222
        bcol = t.get("band", t["acc"])
        bd.rounded_rectangle((x0 + 40, by0, x1 - 40, by1), 24, fill=bcol)
        bf = fit(bd, S["banner"], "Black", 56, 700)
        bw = bd.textlength(S["banner"], font=bf)
        cyb = (by0 + by1) / 2
        bd.text((540 + 34, cyb), S["banner"], font=bf, fill="white", anchor="mm")
        _sun(bd, 540 + 34 - bw / 2 - 52, cyb, 16, t.get("sun", "#ffc83d"))
        top = 100
    bd.text((540, y0 + 190 + top), S["title"], font=fit(bd, S["title"], "Black", 62, 860), fill=NAVY, anchor="mm")
    bd.text((540, y0 + 255 + top), S["sub"], font=fit(bd, S["sub"], "SemiBold", 32, 860), fill=GREY, anchor="mm")
    line = lambda yy, a=.15: bd.line((x0 + 55, yy, x1 - 55, yy), fill=mix(t["paper"], NAVY, a), width=3)
    line(y0 + 295 + top)
    yd = y0 + 345 + top
    for lab, val in S["head_rows"]:
        bd.text((x0 + 55, yd), lab, font=F(28, "Bold"), fill=t["muted"], anchor="lm")
        bd.text((x1 - 55, yd), val, font=fit(bd, val, "ExtraBold", 40, 600), fill=NAVY, anchor="rm")
        line(yd + 45, .08)
        yd += 80
    shift = yd - (y0 + 425)   # extra head rows push the count block down
    yb = y1 - 80   # REF row at the bottom of the ticket
    if S.get("ref"):
        line(yb)
        bd.text((x0 + 55, yb + 40), "REF", font=F(28, "Bold"), fill=t["muted"], anchor="lm")
        bd.text((x1 - 55, yb + 40), S["ref"], font=F(36, "Black"), fill=t["muted"], anchor="rm")
    if S.get("note"):
        bd.text((x0 + 55, yb - 28), S["note"], font=F(24, "SemiBold"), fill=t["muted"], anchor="lm")
    bd.rounded_rectangle((150, 1730, 930, 1815), 43, fill=t["acc"])
    bd.text((540, 1772), "Live times: " + SITE, font=fit(bd, "Live times: " + SITE, "ExtraBold", 38, 740), fill="white", anchor="mm")
    bd.text((540, 1852), S.get("follow", "Follow for daily Northern Beaches bus updates"), font=F(30, "Bold"), fill=NAVY, anchor="mm")
    bd.text((540, 1895), FOOT, font=fit(bd, FOOT, "SemiBold", 22, 1000), fill=t["foot"], anchor="mm")

    rows = S["rows"]
    gframes = ghost_frames(96) if any(lab.startswith("SUSPECTED GHOST") for lab, _, _ in rows) else []
    top_rows, bottom_rows = 925 + shift, yb - (45 if S.get("note") else 10)
    step = min(130, (bottom_rows - top_rows) // max(1, len(rows)))
    # 13 Dec 2026 (owner's call, from the 1 Dec Reel that drew ~3x the usual views): the big number counts up
    # fast, done in ~1 s with the % line under it, then the facts flap in quickly: SERVICE rating settled by
    # ~1.4 s, longest wait, worst route and peak hours by ~2 s, all settled by ~2.4 s. Same card, fonts and colours.
    count_f = int(fps * 1.0)
    # Facts arrive like an old split-flap arrivals board: each value's characters flick through random
    # letters/digits and settle left to right; rows start one after another
    flip_f = int(fps * 0.6)
    row_start = int(fps * 0.8)
    row_f = max(1, int((fps * 2.4 - row_start - flip_f) / max(1, len(rows) - 1)))   # stagger between rows
    total_anim = max(count_f, row_start + row_f * (len(rows) - 1) + flip_f) + 2
    # 11 Dec 2026 (owner's call): every FB/IG video (7am story, daily + weekly Reels) runs 3x the animation,
    # so the finished card holds twice as long again for people to read the results
    # lengths stay as they were before the faster opening (story ~12 s, daily ~15 s, weekly ~18 s): the time
    # saved goes on holding the finished card
    seconds = round(HOLD_MULT * max(total_anim, int(seconds * fps * 0.5) + 2) / fps, 2)
    if gframes:   # keep drawing frames so the ghost keeps bobbing through the hold
        total_anim = max(total_anim, int(seconds * fps) - fps)
    hook_img, hook_f, hook_fade = None, int(fps * 2.6), int(fps * 0.4)
    if S.get("hook"):   # 7 Dec 2026: the day's hook in big type for the first ~2.5s (Reels are silent)
        hook_img = _hook_banner(S["hook"], S["count_col"], (x0, y0 + 130 + top, x1, y0 + 300 + top), Wd, Hd)
    last = None
    with tempfile.TemporaryDirectory() as tmp:
        for i in ([total_anim - 1] if S.get("still_only") else range(total_anim)):
            fr = base.copy()
            dr = ImageDraw.Draw(fr)
            a = min(1.0, i / count_f)
            ease = 1 - (1 - a) ** 3
            shown = round(S["count"] * ease)
            dr.text((540, 505 + shift), S["count_label"], font=F(32, "Bold"), fill=t["muted"], anchor="mm")
            # colour climbs with the count (green -> yellow -> orange -> red) as it ticks up, landing on the final band
            # it always lands on the SERVICE rating colour so the number and the rating word match
            cols = [c for _, c in RATINGS]
            fi = cols.index(S["count_col"]) if S["count_col"] in cols else None
            ncol = cols[min(fi, int(fi * ease + 0.5))] if fi is not None else (S["count_col"] if a >= 1 else NAVY)
            if S.get("count_of"):   # "8 of 1,841" on one line: big count, smaller "of N" on the same baseline
                fb, fo = F(200, "Black"), F(76, "ExtraBold")
                num, of = f"{shown:,}", f" of {S['count_of']:,}"
                wn, wo = dr.textlength(num, font=fb), dr.textlength(of, font=fo)
                fz = 200
                while wn + wo > (860 - FACE_SZ - 20 if S.get("face") else 860) and fz > 120:   # big weekly totals ("1,234 of 21,600"): shrink to fit
                    fz -= 10
                    fb, fo = F(fz, "Black"), F(int(fz * .38), "ExtraBold")
                    wn, wo = dr.textlength(num, font=fb), dr.textlength(of, font=fo)
                gc = 540 - (FACE_SZ + 20) / 2 if S.get("face") else 540   # make room for the face on the right
                xs, bl = gc - (wn + wo) / 2, 640 + shift + 72
                dr.text((xs, bl), num, font=fb, fill=ncol, anchor="ls")
                dr.text((xs + wn, bl), of, font=fo, fill=NAVY, anchor="ls")
            else:
                dr.text((540, 640 + shift), f"{shown:,}", font=F(200, "Black"), fill=ncol, anchor="mm")
            if S.get("face") and fi is not None:   # surfer face changes mood as the count climbs
                # new record (count beats every earlier day/week): face climbs past wailing to steam + screaming
                fc = surfer_face((5 if S.get("record") else fi) * ease, FACE_SZ, S.get("weather"))
                fx = int(gc + (wn + wo) / 2 + 20) if S.get("count_of") else 540 + 160
                fr.paste(fc, (fx, int(640 + shift - FACE_SZ / 2)), fc)
            if a >= 1:
                fs = 50   # shrink to fit the ticket on busy days ("of 3,453 trips · about 1 in 21")
                while fs > 34 and dr.textlength(S["count_sub"], font=F(fs, "ExtraBold")) > 860:
                    fs -= 2
                dr.text((540, 785 + shift), S["count_sub"], font=F(fs, "ExtraBold"), fill=NAVY, anchor="mm")
            dr.line((x0 + 55, 855 + shift, x1 - 55, 855 + shift), fill=mix(t["paper"], NAVY, .15), width=3)
            y = top_rows - 40
            for k, (lab, val, col) in enumerate(rows):
                p = (i - row_start - k * row_f) / flip_f
                if p <= 0:
                    break
                p = min(1.0, p)
                e = min(1.0, p * 4)   # quick fade-in; the flapping does the rest
                if p < 1:
                    val = _flap(val, p, i, k)
                layer = Image.new("RGBA", (Wd, 130), (0, 0, 0, 0))
                ld = ImageDraw.Draw(layer)
                lab_main, rng = _split(lab)
                ld.text((x0 + 55, 8), lab_main + (f"  ·  {rng}" if rng else ""), font=F(26, "Bold"), fill=t["muted"])
                gw = 110 if lab.startswith("SUSPECTED GHOST") and gframes else 0
                ld.text((x0 + 55, 44), val, font=fit(ld, val, "ExtraBold", 46, x1 - x0 - 110 - gw), fill=col)
                if gw:
                    layer.alpha_composite(gframes[i % len(gframes)], (x1 - 55 - 96, 10))
                if p < 1:
                    layer.putalpha(layer.getchannel("A").point(lambda v, e=e: int(v * e)))
                fr.alpha_composite(layer, (0, y))
                y += step
            if hook_img is not None and i < hook_f:   # opening hook banner over the title, fades out by ~2.6s
                hb = hook_img
                if i >= hook_f - hook_fade:
                    e = (hook_f - i) / hook_fade
                    hb = hook_img.copy()
                    hb.putalpha(hb.getchannel("A").point(lambda v, e=e: int(v * e)))
                fr.alpha_composite(hb, (0, 0))
            fr.convert("RGB").save(os.path.join(tmp, f"f{i:03d}.png"))
            last = fr
        if still and last is not None:
            last.convert("RGB").save(still, "PNG", optimize=True)
        if S.get("still_only"):
            return still
        hold = max(1, seconds - total_anim / fps)
        cmd = [exe, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(tmp, "f%03d.png"),
               *_music_input(), "-af", f"afade=t=out:st={seconds - 1.2:.1f}:d=1.2",
               "-vf", f"tpad=stop_mode=clone:stop_duration={hold:.2f},format=yuv420p",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "128k",
               "-shortest", "-movflags", "+faststart", out_mp4]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(out_mp4):
            print("reel not made:", (r.stderr or "")[-300:])
            return None
    return out_mp4


_FLAP_UP, _FLAP_DIG = "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "0123456789"


def _flap(text, p, frame, row):
    """Split-flap board look: characters settle left to right as p goes 0 -> 1; unsettled letters/digits show
    a random character of the same kind, changing every 2 frames. Spaces and punctuation stay put."""
    out = []
    n = max(1, len(text))
    for j, ch in enumerate(text):
        if p >= 0.25 + 0.75 * (j + 1) / n or not ch.isalnum():
            out.append(ch)
            continue
        pool = _FLAP_DIG if ch.isdigit() else _FLAP_UP
        c = random.Random(f"{row}-{j}-{frame // 2}").choice(pool)
        out.append(c if ch.isupper() or ch.isdigit() else c.lower())
    return "".join(out)


FACE_SZ = 190


def _surfer_core(mood, size=200, weather=None, hat=None):
    """Bus Watch's own beach-bum face (original design), drawn in tools/face_art.py ("Classic HD", 11 Dec 2026):
    tanned, blonde, zinc on the nose, backwards Bus Watch-blue cap, or a Santa hat 1 to 25 Dec (Sydney time).
    mood 0..4 = Good, Fair, Poor, Bad, Extremely bad; 5 = NEW RECORD (red-faced, screaming, steam out the ears).
    Rounded to the nearest stage, so the Reel steps through the faces as the count climbs. Returns RGBA size x size."""
    st = int(round(max(0.0, min(5.0, mood))))
    return draw_face(st, size, weather, hat)


_FACES = {}


def surfer_face(mood, size=200, weather=None, hat=None):
    """Surfer face (see _surfer_core) with the weather on top. Rain/storm: the head sits a little lower and smaller
    so a soft shaded cloud floats well above his cap, with rain falling on him. Cached: the Reels ask for the same
    face on every frame."""
    st = int(round(max(0.0, min(5.0, mood))))
    hat = hat or ("santa" if santa_season() else "cap")
    key = (st, size, weather, hat)
    if key in _FACES:
        return _FACES[key]
    if weather not in ("rain", "storm"):
        _FACES[key] = out = _surfer_core(st, size, weather, hat)
        return out
    k = 4
    S_ = size * k
    canvas = Image.new("RGBA", (S_, S_), (0, 0, 0, 0))
    hs = int(S_ * .70)
    head = _surfer_core(st, hs, weather, hat)
    hx, hy = (S_ - hs) // 2, S_ - hs
    storm = weather == "storm"
    import numpy as np
    # realistic cloud: a height field of many soft puffs, lit from the top left (normal-mapped), flat-ish base
    rr0 = random.Random(21)
    puffs = [(.5, .17, .085)]
    for _ in range(22):
        px = rr0.uniform(.22, .78)
        span = 1 - abs(px - .5) / .3
        puffs.append((px, rr0.uniform(.13, .2) + (1 - span) * .045, rr0.uniform(.035, .06) + .035 * max(0, span)))
    yy, xx = np.mgrid[0:S_, 0:S_].astype(np.float32) / S_
    hf = np.zeros((S_, S_), np.float32)
    for px, py, pr in puffs:
        hf = np.maximum(hf, np.sqrt(np.clip(pr * pr - (xx - px) ** 2 - (yy - py) ** 2, 0, None)))
    hf *= np.clip((.255 - yy) / .03, 0, 1)   # flatten the base
    gy, gx = np.gradient(hf * S_)
    nrm = np.sqrt(gx ** 2 + gy ** 2 + 1)
    L = np.array([-.45, -.65, .62]); L /= np.linalg.norm(L)
    lam = np.clip((-gx * L[0] - gy * L[1] + L[2]) / nrm, 0, 1)
    shade = .35 + .65 * lam ** 1.2
    shade *= .82 + .18 * np.clip((.25 - yy) / .14, 0, 1)   # a touch darker underneath
    lo, hi = (np.array([58, 64, 76]), np.array([150, 158, 172])) if storm else (np.array([150, 162, 180]), np.array([255, 255, 255]))
    rgb = lo + (hi - lo) * shade[..., None]
    alpha = np.clip(hf * S_ / 2.5, 0, 1)
    cl = np.dstack([rgb, alpha[..., None] * 255]).astype(np.uint8)
    cloud = Image.fromarray(cl, "RGBA").filter(ImageFilter.GaussianBlur(S_ * .002))
    shadow = Image.new("RGBA", (S_, S_), (20, 30, 50, 0))
    shadow.putalpha(cloud.getchannel("A").point(lambda v: int(v * .22)).filter(ImageFilter.GaussianBlur(S_ * .02)))
    canvas.alpha_composite(shadow, (0, int(S_ * .03)))
    edge_l = Image.new("RGBA", (S_, S_), (0, 0, 0, 0))   # no hard outline: realistic clouds don't have one
    # rain falling from the cloud onto him (behind the head a little, over it a little)
    rain_b = Image.new("RGBA", (S_, S_), (0, 0, 0, 0))
    rain_f = Image.new("RGBA", (S_, S_), (0, 0, 0, 0))
    rr = random.Random(5)
    for i in range(30 if storm else 22):
        x = rr.uniform(.27, .76) * S_
        y = rr.uniform(.26, .92) * S_
        ln = rr.uniform(.05, .08) * S_
        tgt = ImageDraw.Draw(rain_f if i % 3 == 0 else rain_b)
        tgt.line((x, y, x - ln * .25, y + ln), fill=(110, 185, 240, 170), width=max(2, int(S_ * .008)))
    canvas.alpha_composite(rain_b)
    canvas.alpha_composite(head.resize((hs, hs), Image.LANCZOS), (hx, hy))
    canvas.alpha_composite(rain_f)
    canvas.alpha_composite(edge_l)
    canvas.alpha_composite(cloud)
    if storm:   # lightning bolt with a soft glow
        bolt = Image.new("RGBA", (S_, S_), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bolt)
        bx, by = .6 * S_, .24 * S_
        pts = [(bx, by), (bx - .06 * S_, by + .12 * S_), (bx - .01 * S_, by + .12 * S_), (bx - .05 * S_, by + .23 * S_),
               (bx + .05 * S_, by + .085 * S_), (bx, by + .085 * S_), (bx + .035 * S_, by)]
        bd.polygon(pts, fill=(255, 214, 60, 255))
        glow = bolt.filter(ImageFilter.GaussianBlur(S_ * .015))
        canvas.alpha_composite(glow)
        canvas.alpha_composite(bolt)
    out = canvas.resize((size, size), Image.LANCZOS)
    _FACES[key] = out
    return out

def cxl_colour(cxl, sched):
    """Colour for the big cancelled count: cancellations only, same bands as the rating dial
    (green under 1%, yellow 1-3%, orange 3-6%, red 6-10%, dark red 10%+). The SERVICE rating row
    keeps the overall colour, which also counts late buses."""
    if not sched:
        return NAVY
    v = round(100 * cxl / sched, 1)
    cols = [c for _, c in RATINGS]
    for i, edge in enumerate([1, 3, 6, 10]):
        if v <= edge:
            return cols[i]
    return cols[4]


def daily_reel(D, out_mp4, seconds=10, fps=24, still=None):
    """Daily Reel, 1080x1920, standard Opal blue ticket: cancelled count ticks up, then each fact slides in.
    Silent. still: also save the finished last frame as a PNG (used as the cover). Returns the mp4 path, or None."""
    rows = [("SERVICE TODAY", D["rating"].upper(), D["rcol"])]
    if D.get("gap"):
        rows.append(("LONGEST WAIT", D["gap"], NAVY))
    if D.get("worst"):
        rows.append(("WORST ROUTE", f"{D['worst'][0]}  ({D['worst'][1]} cancelled)", NAVY))
    if D["pm"][1] or D["am"][1]:
        rows.append(("CANCELLED IN PEAK HOURS", f"Morning {D['am'][1]}  ·  Evening {D['pm'][1]}", NAVY))
    if D.get("ghosts"):
        rows.append(("SUSPECTED GHOST BUSES*", f"{D['ghosts']} due, but no bus showed up", NAVY))
    rows.append((D.get("wk_label", "Last 7 days").upper(), f"{D['wk_cxl']:,} cancelled (about {D['wk_pct']} trips)", NAVY))
    if D.get("weather"):   # context only (11 Dec 2026)
        rows.append(("WEATHER", D['weather']['label'], NAVY))
    S = {"title": "How are the buses going today?", "weather": (D.get("weather") or {}).get("kind"), "sub": "Northern Beaches buses so far today",
         "head_rows": [("DAY & TIME", f"{D['when']} · {D['at']}")],
         "pill": day_pill(D.get("when")),
         "count_label": "TRIPS CANCELLED SO FAR", "count": D["cxl"], "count_col": D["rcol"], "face": True,
         "record": D.get("record", False), "count_of": D.get("sched"),
         "count_sub": (f"{100 * D['cxl'] / D['sched']:.1f}% of trips cancelled" if D.get("sched") else f"about {D['cxl_pct']} trips"), "rows": rows, "ref": D.get("ref"),
         "hook": D.get("hook", ""),
         "note": "*No bus seen on tracking. Some may be faulty trackers." if D.get("ghosts") else ""}
    return _standard_reel(S, out_mp4, seconds, fps, still, TICKET[0])


def weekly_reel(W, out_mp4, seconds=12, fps=24, still=None):
    """Monday Reel, 1080x1920: the same standard ticket as the daily, in teal, for the week just gone.
    Silent. still: also save the finished last frame as a PNG. Returns the mp4 path, or None."""
    t = W["total"]
    nm, nc = RATINGS[min(int(W["score"]), 4)]
    rows = [("SERVICE LAST WEEK", nm.upper(), nc)]
    if W.get("on"):
        rows.append(("ON TIME", W["on"], NAVY))
    if W.get("bad_day"):
        rows.append(("WORST DAY", re.sub(r"^Worst day:\s*", "", W["bad_day"]), NAVY))
    if W.get("worst"):
        rows.append(("MOST CANCELLED ROUTES", "   ".join(f"{rt} ({c})" for rt, c, _ in W["worst"]), NAVY))
    if W.get("change"):
        rows.append(("VS THE WEEK BEFORE", W["change"], NAVY))
    if W.get("weekend"):
        we = re.sub(r"^Weekend:\s*", "", W["weekend"])
        we = re.sub(r"\(about (1 in \d+) trips\), vs about (1 in \d+) on other weekends", r"(\1) · other weekends \2", we)
        rows.append(("WEEKEND", we, NAVY))
    head = [("DAY & TIME", W.get("posted", ""))] if W.get("posted") else []
    head.append(("PERIOD", W["when"]))
    S = {"title": "How did the buses go last week?", "sub": "Northern Beaches buses, Monday to Sunday",
         "pill": "WEEK IN REVIEW", "head_rows": head,
         "count_label": "TRIPS CANCELLED LAST WEEK", "count": t["cxl"], "count_col": nc, "face": True,
         "record": W.get("record", False), "count_of": t.get("sched"),
         "count_sub": (f"{100 * t['cxl'] / t['sched']:.1f}% of trips cancelled" if t.get("sched") else f"about {W['pct']} trips"), "rows": rows, "ref": W.get("ref"),
         "follow": "Free alerts when your bus is cancelled",
         # 26 Dec 2026: open on the answer, not the question (Meta's creator tool flagged slow openings)
         "hook": (f"{t['cxl']:,} cancelled last week (about 1 in {round(t['sched'] / t['cxl']):,} trips)"
                  if t.get("sched") and t["cxl"] else "No buses cancelled last week")}
    return _standard_reel(S, out_mp4, seconds, fps, still, TEAL_TICKET)


def draw_story(D, path):
    """Morning story fallback (live data stale), 1080x1920: yesterday's full result as a tall ticket in the
    7am story's violet with a MORNING UPDATE pill (12 Dec 2026), so it doesn't look like the daily Reel."""
    t = MORNING_TICKET
    W, H = 1080, 1920
    im = Image.new("RGBA", (W, H), t["bg"])
    dr = ImageDraw.Draw(im)
    for y in range(0, W + H, 60):
        dr.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
    dr.text((540, 130), "Good morning, Beaches ☀", font=F(60, "Black"), fill=NAVY, anchor="mm")
    sub = "How the Northern Beaches buses went " + D["short_day"]
    dr.text((540, 200), sub, font=fit(dr, sub, "SemiBold", 34, 960), fill=t["foot"], anchor="mm")
    x0, y0, x1, y1 = 70, 260, 1010, 1700
    card(im, (x0, y0, x1, y1), 36, t["paper"], 22, 10, 60)
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((x0, y0, x1, y0 + 120), 36, fill=t["acc"])
    dr.rectangle((x0, y0 + 60, x1, y0 + 120), fill=t["acc"])
    bus(dr, x0 + 45, y0 + 38, 30, "white", t["acc"], "white", None)
    head = "NORTHERN BEACHES BUSES"
    pf = F(24, "Black")
    pw = dr.textlength("MORNING UPDATE", font=pf) + 36
    dr.rounded_rectangle((x1 - 40 - pw, y0 + 38, x1 - 40, y0 + 82), 22, fill="white")
    dr.text((x1 - 40 - pw / 2, y0 + 60), "MORNING UPDATE", font=pf, fill=t["acc"], anchor="mm")
    dr.text((x0 + 130, y0 + 60), head, font=fit(dr, head, "Black", 38, x1 - 40 - x0 - 130 - pw - 20),
            fill="white", anchor="lm")
    on = f"{D['on_pct']:.0f}%" if D.get("on_pct") is not None else "–"
    rows = ([("REF", D["ref"], t["muted"])] if D.get("ref") else []) + [("SERVICE", D["rating"].upper(), D["rcol"]),
            ("TRIPS CANCELLED", f"{D['cxl']:,}  ({D['cxl_pct']} trips)", NAVY),
            ("ON TIME", on, NAVY)]
    if D.get("vs"):
        rows.append(D["vs"])
    if D["am"][1] or D["pm"][1]:
        rows += [("MORNING PEAK", f"{D['am'][1]} cancelled ({D['am'][0]} trips)", NAVY),
                 ("EVENING PEAK", f"{D['pm'][1]} cancelled ({D['pm'][0]} trips)", NAVY)]
    if D.get("gap"):
        rows.append(("LONGEST WAIT", D["gap"], NAVY))
    if D.get("worst"):
        rows.append(("WORST ROUTE", f"{D['worst'][0]}  ({D['worst'][1]} cancelled)", NAVY))
    if D.get("ghosts"):
        frm = f" (from {D['ghost_since']})" if D.get("ghost_since") else ""
        rows.append(("SUSPECTED GHOST BUSES*", f"{D['ghosts']} trips{frm}", NAVY))
    rows.append((D.get("wk_label", "Last 7 days").upper(), f"{D['wk_cxl']:,} cancelled (about {D['wk_pct']} trips)", NAVY))
    y = y0 + 165
    for lab, val, col in rows:
        lab, rng = _split(lab)
        dr.text((x0 + 55, y + 4 - (12 if rng else 0)), lab, font=F(26, "Bold"), fill=t["muted"])
        if rng:
            dr.text((x0 + 55, y + 34), rng, font=F(22, "SemiBold"), fill=t["muted"])
        room = min(520, x1 - 55 - (x0 + 55 + dr.textlength(lab, font=F(26, "Bold"))) - 30)
        dr.text((x1 - 55, y - 4), val, font=fit(dr, val, "ExtraBold", 40, room), fill=col, anchor="ra")
        y += 84
        dr.line((x0 + 55, y - 26, x1 - 55, y - 26), fill=mix(t["paper"], "#000000", .08), width=2)
    if D.get("ghosts"):
        y += 4
        dr.text((x0 + 55, y - 12), "*No bus reported its position on these trips. Some may be faulty trackers.",
                font=F(22, "SemiBold"), fill=t["muted"])
        y += 30
    py = max(y + 10, 1230)
    for x in range(x0 + 30, x1 - 20, 28):
        dr.line((x, py, x + 14, py), fill=t["muted"], width=3)
    dr.ellipse((x0 - 30, py - 30, x0 + 30, py + 30), fill=t["bg"])
    dr.ellipse((x1 - 30, py - 30, x1 + 30, py + 30), fill=t["bg"])
    cy = min(py + 250, max(1480, py + 220))   # a full card: pull the dial up so it stays inside the ticket
    dial(im, 540, cy, 175, D["score"], "", ring=t["paper"], show_name=False)
    dr = ImageDraw.Draw(im)
    dr.text((540, cy + 62), "YESTERDAY'S SERVICE", font=F(26, "Bold"), fill=t["muted"], anchor="mm")
    dr.text((540, cy + 118), D["rating"].upper(), font=F(64, "Black"), fill=D["rcol"], anchor="mm")
    dr.rounded_rectangle((150, 1760, 930, 1850), 45, fill=t["acc"])
    dr.text((540, 1805), "Live all day: " + SITE, font=F(38, "ExtraBold"), fill="white", anchor="mm")
    dr.text((540, 1890), FOOT, font=fit(dr, FOOT, "SemiBold", 24, 1000), fill=t["foot"], anchor="mm")
    im.convert("RGB").save(path, "PNG", optimize=True)


def draw_morning_story_old(D, path):
    """Morning story, 1080x1920: the network right now, trips already cancelled for later today, and one line on
    yesterday. Every figure says which time window it covers."""
    t = TICKET[0]
    W, H = 1080, 1920
    im = Image.new("RGBA", (W, H), t["bg"])
    dr = ImageDraw.Draw(im)
    for y in range(0, W + H, 60):
        dr.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
    # standard layout (5 Dec 2026, same as hand-made cards): title, subtitle and REF all inside the ticket
    x0, y0, x1, y1 = 70, 60, 1010, 1700
    card(im, (x0, y0, x1, y1), 36, t["paper"], 22, 10, 60)
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((x0, y0, x1, y0 + 120), 36, fill=t["acc"])
    dr.rectangle((x0, y0 + 60, x1, y0 + 120), fill=t["acc"])
    bus(dr, x0 + 45, y0 + 38, 30, "white", t["acc"], "white", None)
    head = "NORTHERN BEACHES BUSES"
    dr.text((x0 + 130, y0 + 60), head, font=fit(dr, head, "Black", 38, x1 - 40 - x0 - 130),
            fill="white", anchor="lm")
    title = f"As at {D['at']}"
    dr.text((540, y0 + 190), title, font=F(66, "Black"), fill=NAVY, anchor="mm")
    sub = "Northern Beaches buses this morning"
    dr.text((540, y0 + 255), sub, font=fit(dr, sub, "SemiBold", 32, 860), fill=GREY, anchor="mm")
    dr.line((x0 + 55, y0 + 295, x1 - 55, y0 + 295), fill=mix(t["paper"], NAVY, .15), width=3)
    upto = D["at"]
    rows = [("DAY & TIME", f"{D['day']} · {upto}", NAVY)] + [
            ("section", "SO FAR TODAY", f"first bus to {upto}"),
            ("TRIPS CANCELLED", f"{D['cxl_due']:,} of {D['due']:,}", NAVY)]
    if D.get("on_pct") is not None:
        rows.append(("ON TIME", f"{D['on_pct']:.0f}%", NAVY))
    if D.get("gap"):
        rows.append(("LONGEST WAIT", D["gap"], NAVY))
    if D.get("ghosts"):
        frm = f" (from {D['ghost_since']})" if D.get("ghost_since") else ""
        rows.append(("SUSPECTED GHOST BUSES*", f"{D['ghosts']} trips{frm}", NAVY))
    rows.append(("section", "CANCELLED FOR LATER TODAY", f"{upto} to last bus"))
    if D["ahead"]:
        rows.append(("STILL TO COME", f"{D['ahead']:,} cancelled", "#d62d20"))
        if D.get("am_ahead_open"):
            rows.append(("IN MORNING PEAK 6–9AM", f"{D['am_ahead']:,}", NAVY))
        for lab, times in D.get("ahead_lines", []):
            rows.append((lab, times, NAVY))
    else:
        rows.append(("STILL TO COME", "None cancelled yet", "#2e9e3e"))
    y = y0 + 335
    # tighten the rows on busy mornings so the dial and yesterday's line always fit below the perforation
    secs = sum(1 for r in rows if r[0] == "section")
    step = max(54, min(76, int((1340 - (75 if D.get("ref") else 0) - y - 10 - (26 if D.get("ghosts") else 0) - secs * 62) / max(1, len(rows) - secs))))
    for r in rows:
        if r[0] == "section":
            dr.text((x0 + 55, y + 6), r[1], font=F(30, "Black"), fill=t["acc"])
            dr.text((x1 - 55, y + 10), r[2], font=F(24, "SemiBold"), fill=t["muted"], anchor="ra")
            y += 62
            continue
        lab, val, col = r
        lab, rng = _split(lab)
        dr.text((x0 + 55, y + 4 - (12 if rng else 0)), lab, font=F(24, "Bold"), fill=t["muted"])
        if rng:
            dr.text((x0 + 55, y + 32), rng, font=F(21, "SemiBold"), fill=t["muted"])
        room = min(560, x1 - 55 - (x0 + 55 + max(dr.textlength(lab, font=F(24, "Bold")), dr.textlength(rng, font=F(21, "SemiBold")) if rng else 0)) - 30)
        dr.text((x1 - 55, y - 4), val, font=fit(dr, val, "ExtraBold", 36 if lab.startswith("ROUTE") else 38, room), fill=col, anchor="ra")
        y += step
        dr.line((x0 + 55, y - 22, x1 - 55, y - 22), fill=mix(t["paper"], "#000000", .08), width=2)
    if D.get("ghosts"):
        dr.text((x0 + 55, y - 10), "*No bus reported its position on these trips. Some may be faulty trackers.",
                font=F(21, "SemiBold"), fill=t["muted"])
        y += 26
    py = max(y + 10, 1180)
    for x in range(x0 + 30, x1 - 20, 28):
        dr.line((x, py, x + 14, py), fill=t["muted"], width=3)
    dr.ellipse((x0 - 30, py - 30, x0 + 30, py + 30), fill=t["bg"])
    dr.ellipse((x1 - 30, py - 30, x1 + 30, py + 30), fill=t["bg"])
    yb = y1 - (75 if D.get("ref") else 0)   # REF row sits at the bottom of the ticket
    room = yb - py
    r = max(110, min(165, int((room - 230) * 0.75)))
    cy = py + 40 + r
    dial(im, 540, cy, r, D["score"], "", ring=t["paper"], show_name=False)
    dr = ImageDraw.Draw(im)
    dr.text((540, cy + 50), f"SERVICE RIGHT NOW (LAST 60 MIN TO {upto.upper()})", font=F(24, "Bold"), fill=t["muted"], anchor="mm")
    dr.text((540, cy + 100), D["rating"].upper(), font=F(58, "Black"), fill=D["rcol"], anchor="mm")
    if D.get("yline"):
        dr.text((540, min(yb - 40, cy + 160)), D["yline"], font=fit(dr, D["yline"], "SemiBold", 26, 880), fill=t["muted"], anchor="mm")
    if D.get("ref"):
        dr.line((x0 + 55, yb, x1 - 55, yb), fill=mix(t["paper"], NAVY, .15), width=3)
        dr.text((x0 + 55, yb + 38), "REF", font=F(26, "Bold"), fill=t["muted"], anchor="lm")
        dr.text((x1 - 55, yb + 38), D["ref"], font=F(34, "Black"), fill=t["muted"], anchor="rm")
    dr.rounded_rectangle((150, 1760, 930, 1850), 45, fill=t["acc"])
    dr.text((540, 1805), "Live all day: " + SITE, font=F(38, "ExtraBold"), fill="white", anchor="mm")
    dr.text((540, 1890), FOOT, font=fit(dr, FOOT, "SemiBold", 24, 1000), fill=t["foot"], anchor="mm")
    im.convert("RGB").save(path, "PNG", optimize=True)


def draw_morning_story(D, path, mp4=None):
    """6:45am story, 1080x1920, standard Reel layout, violet MORNING UPDATE look. Reworked 25 Dec 2026 (owner's
    ask): leads with trips already cancelled for the rest of the morning, grouped by route (numbers and counts
    only, never a trip time, bus or driver), then the last hour's buses and share on time, then a small line on
    yesterday. Nothing cancelled ahead is said plainly as good news."""
    upto = D["at"]
    total, routes = D.get("am_total", 0), D.get("am_routes") or []
    # colour + face: none ahead = green, then yellow / orange / red as the count grows
    band = 0 if not total else 1 if total <= 5 else 2 if total <= 15 else 3
    col = RATINGS[band][1]
    rows = []
    if routes:
        top = " · ".join(f"{r} ({k})" for r, k in routes[:4])
        rows.append(("WORST HIT", top, RATINGS[3][1]))
        rest = sorted(routes[4:], key=lambda rk: (not rk[0][:1].isdigit(), int("".join(c for c in rk[0] if c.isdigit()) or 0), rk[0]))
        if rest:
            more = ", ".join(r for r, _ in rest[:7]) + (f" +{len(rest) - 7} more" if len(rest) > 7 else "")
            rows.append(("ALSO ON", more, NAVY))
    else:
        rows.append((f"CANCELLATIONS AHEAD · {upto} to midday", "None so far. Good news!", RATINGS[0][1]))
    if D.get("lh_ran"):
        run = f"{D['lh_ran']:,} trips ran"
        if D.get("lh_on_pct") is not None:
            run += f" · {D['lh_on_pct']:.0f}% on time"
        rows.append(("RUNNING NOW · last 60 min", run, NAVY))
    if D.get("pm_ahead"):
        rows.append(("AFTER MIDDAY", f"{D['pm_ahead']:,} more already cancelled", NAVY))
    S = {"title": "Is my bus cancelled this morning?", "weather": (D.get("weather") or {}).get("kind"),
         "sub": f"Northern Beaches buses · as at {upto}",
         "head_rows": [("DAY & TIME", f"{D['day']} · {upto}")],
         "pill": day_pill(D.get("day")),
         "count_label": "CANCELLED AHEAD THIS MORNING", "count": total, "count_col": col, "face": True,
         "count_sub": (f"trips on {len(routes)} route{'s' if len(routes) != 1 else ''}, {upto} to midday" if total
                       else "Nothing cancelled ahead this morning"),
         "rows": rows, "ref": D.get("ref"), "still_only": not mp4,   # mp4 given = 8 s video story with music
         "note": D.get("ysmall", ""),   # yesterday, small line at the bottom of the ticket
         "follow": "Free alerts when your bus is cancelled", "banner": "MORNING UPDATE",
         # 26 Dec 2026: open on the answer over the question for the first ~2.5 s, as the daily Reel does
         "hook": (f"{total:,} trip{'s' if total != 1 else ''} already cancelled before midday" if total
                  else "Nothing cancelled ahead this morning")}
    import tempfile
    return _standard_reel(S, mp4 or os.path.join(tempfile.gettempdir(), "bw_story_unused.mp4"), 8 if mp4 else 10, 24, path, MORNING_TICKET)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, HERE)
    import post_social as ps
    out = os.path.join(ps.OUT_DIR, "styles")
    os.makedirs(out, exist_ok=True)
    D = ps.card_data(*sys.argv[1:2])
    for i, (name, _, _) in enumerate(POOL):
        draw_daily(D, os.path.join(out, f"{i + 1:02d}.png"), index=i)
        print(i + 1, name)


def ghost_frames(size=128, n=16):
    """Our own little sheet ghost, bobbing and swaying, as RGBA frames (for assets/ghost.gif and the daily Reel)."""
    import math
    frames = []
    S = 4 * size   # draw big, then shrink for smooth edges
    for i in range(n):
        ph = 2 * math.pi * i / n
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        bob = int(math.sin(ph) * S * 0.05)
        cx, top, w = S // 2, int(S * 0.14) + bob, int(S * 0.56)
        x0, x1, bot = cx - w // 2, cx + w // 2, int(S * 0.80) + bob
        wave = []   # wavy hem: 3 scallops that ripple
        steps = 48
        for k in range(steps + 1):
            x = x1 - (x1 - x0) * k / steps
            y = bot + S * 0.045 * math.sin(3 * 2 * math.pi * k / steps + ph * 2)
            wave.append((x, y))
        body = [(x0, top + w // 2)] + [(cx + (w // 2) * math.cos(math.pi + math.pi * k / 24),
                                         top + w // 2 + (w // 2) * math.sin(math.pi + math.pi * k / 24)) for k in range(25)]
        poly = body + [(x1, top + w // 2)] + wave + [(x0, top + w // 2)]
        lw = max(6, S // 40)
        d.polygon(poly, fill="#ffffff")
        d.line(poly + [poly[0]], fill="#44515e", width=lw, joint="curve")
        ex = int(S * 0.09) + int(math.sin(ph) * S * 0.012)   # eyes glance side to side a little
        for sx in (-1, 1):
            ecx, ecy = cx + sx * ex, top + int(w * 0.42)
            d.ellipse((ecx - S * 0.035, ecy - S * 0.055, ecx + S * 0.035, ecy + S * 0.055), fill="#1f2933")
        mcx, mcy = cx, top + int(w * 0.68)
        d.ellipse((mcx - S * 0.03, mcy - S * 0.035, mcx + S * 0.03, mcy + S * 0.035), fill="#1f2933")
        frames.append(im.resize((size, size), Image.LANCZOS))
    return frames


def save_ghost_gif(path, size=64):
    """Write the animated ghost as a looping transparent GIF."""
    out = []
    for fr in ghost_frames(size):
        a = fr.getchannel("A").point(lambda v: 255 if v > 110 else 0)
        rgb = Image.new("RGB", fr.size, (255, 0, 255))
        rgb.paste(fr.convert("RGB"), mask=a)
        p = rgb.quantize(colors=32, method=Image.MEDIANCUT, dither=Image.NONE)
        pal = p.getpalette()[:96]
        key = min(range(32), key=lambda k: abs(pal[3 * k] - 255) + pal[3 * k + 1] + abs(pal[3 * k + 2] - 255))
        p.info["transparency"] = key
        out.append(p)
    out[0].save(path, save_all=True, append_images=out[1:], duration=90, loop=0, disposal=2, transparency=out[0].info["transparency"])
    return path
