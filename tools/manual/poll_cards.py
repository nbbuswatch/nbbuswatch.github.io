"""Bus Watch poll cards (8 Dec 2026), standard hand-made ticket shell (blue bar, REF last row, source footer).
Every poll card uses the same fixed grid so a set looks uniform: QUICK POLL label, question (same box, font
shrinks to fit), "comment a number" pill, DAY & TIME, option buttons (equal size, centred in the same area),
RESULTS and REF rows at fixed heights. Polls come from data/social/polls.json.
Run: python tools/manual/poll_cards.py  -> data/social/copies/<ref>.png"""
import json, sys
sys.path.insert(0, 'tools')
from card_styles import *
from PIL import Image, ImageDraw

DAYTIME = "Tue 8 Dec 2026 · 7:55am"
EXAMPLE_ROUTES = ["199", "B1", "155", "166", "144", "100", "180", "176X"]


def wrap(dr, text, size, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if dr.textlength(t, font=F(size, "Black")) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    return lines + [cur]


def make(p):
    t = TICKET[0]; W, H = 1080, 1350
    im = Image.new("RGBA", (W, H), t["bg"]); dr = ImageDraw.Draw(im)
    for y in range(0, W + H, 60): dr.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
    x0, y0, x1, y1 = 60, 50, 1020, 1205
    card(im, (x0, y0, x1, y1), 36, t["paper"], 22, 10, 60); dr = ImageDraw.Draw(im)
    acc, rule = t["acc"], mix(t["paper"], NAVY, .15)
    # header bar
    dr.rounded_rectangle((x0, y0, x1, y0 + 110), 36, fill=acc); dr.rectangle((x0, y0 + 60, x1, y0 + 110), fill=acc)
    bus(dr, x0 + 45, y0 + 33, 30, "white", acc, "white", None)
    dr.text((x0 + 130, y0 + 55), "NORTHERN BEACHES BUSES", font=F(38, "Black"), fill="white", anchor="lm")
    dr.rounded_rectangle((x1 - 190, y0 + 30, x1 - 40, y0 + 80), 25, fill="white")
    dr.text((x1 - 115, y0 + 55), "POLL", font=F(28, "Black"), fill=acc, anchor="mm")
    # question: fixed box 250-430, up to 3 lines, font shrinks until it fits
    dr.text((540, 205), "QUICK POLL", font=F(30, "Black"), fill=acc, anchor="mm")
    size = 54   # same size on every card so a set looks uniform; shrinks only if a question needs 4+ lines
    while len(wrap(dr, p["question"], size, 860)) > 3 and size > 40:
        size -= 2
    lines = wrap(dr, p["question"], size, 860)
    lh = size + 8
    ytop = 335 - lh * len(lines) / 2 + lh / 2
    for i, ln in enumerate(lines):
        dr.text((540, ytop + i * lh), ln, font=F(size, "Black"), fill=NAVY, anchor="mm")
    # how to vote pill
    keys = [o.get("key", "") for o in p["options"]]
    numbered = all(k.isdigit() and len(k) == 1 for k in keys)
    how = ("COMMENT " + ", ".join(keys[:-1]) + " OR " + keys[-1] + " TO VOTE") if numbered else "COMMENT YOUR ROUTE NUMBER TO VOTE"
    pw = dr.textlength(how, font=F(30, "Black")) + 70
    dr.rounded_rectangle((540 - pw / 2, 446, 540 + pw / 2, 500), 28, fill=mix(t["paper"], acc, .12))
    dr.text((540, 473), how, font=F(30, "Black"), fill=acc, anchor="mm")
    dr.line((x0 + 50, 530, x1 - 50, 530), fill=rule, width=3)

    def row(y, l, v, c=NAVY, s=38):
        dr.text((x0 + 50, y), l, font=F(30, "Bold"), fill=t["muted"], anchor="lm")
        dr.text((x1 - 50, y), v, font=fit(dr, v, "Black", s, 600), fill=c, anchor="rm")
    row(570, "DAY & TIME", DAYTIME)
    dr.line((x0 + 50, 610, x1 - 50, 610), fill=rule, width=3)
    # options: equal buttons centred in 630-1000
    top, bot, bx0, bx1 = 632, 988, x0 + 50, x1 - 50
    if numbered:
        n = len(keys); gap = 16
        bh = min(84, (bot - top - gap * (n - 1)) / n)
        yb = top + ((bot - top) - (bh * n + gap * (n - 1))) / 2
        for o in p["options"]:
            dr.rounded_rectangle((bx0, yb, bx1, yb + bh), 22, fill="white", outline=mix(t["paper"], acc, .45), width=3)
            cy = yb + bh / 2
            dr.ellipse((bx0 + 18, cy - 28, bx0 + 74, cy + 28), fill=acc)
            dr.text((bx0 + 46, cy), o["key"], font=F(36, "Black"), fill="white", anchor="mm")
            dr.text((bx0 + 100, cy), o["label"], font=fit(dr, o["label"], "Black", 38, bx1 - bx0 - 130), fill=NAVY, anchor="lm")
            yb += bh + gap
    else:
        dr.text((540, 680), "Which route? Just comment its number, e.g.", font=F(32, "SemiBold"), fill=GREY, anchor="mm")
        cols, cw, ch, g = 4, 190, 84, 20
        gx = 540 - (cols * cw + (cols - 1) * g) / 2
        for i, r in enumerate(EXAMPLE_ROUTES):
            cx, cyy = gx + (i % cols) * (cw + g), 730 + (i // cols) * (ch + g)
            dr.rounded_rectangle((cx, cyy, cx + cw, cyy + ch), 22, fill="white", outline=mix(t["paper"], acc, .45), width=3)
            dr.text((cx + cw / 2, cyy + ch / 2), r, font=F(40, "Black"), fill=NAVY, anchor="mm")
        dr.text((540, 960), "Any Northern Beaches route counts", font=F(30, "SemiBold"), fill=GREY, anchor="mm")
    dr.line((x0 + 50, 1008, x1 - 50, 1008), fill=rule, width=3)
    row(1046, "ONE VOTE EACH", "Your latest comment counts", GREY, 32)
    row(1098, "RESULTS", "Posted here when it closes", GREY, 32)
    row(1150, "REF", p["ref"], t["muted"], 32)
    foot = "Northern Beaches bus network (Keolis Region 8) · Poll of Page followers, not a survey"
    dr.text((540, 1245), foot, font=fit(dr, foot, "SemiBold", 26, 980), fill=t["foot"], anchor="mm")
    dr.text((540, 1295), "nbbuswatch.github.io", font=F(34, "Black"), fill=NAVY, anchor="mm")
    out = f"data/social/copies/{p['ref']}.png"
    im.convert("RGB").save(out); return out


if __name__ == "__main__":
    for p in json.load(open("data/social/polls.json", encoding="utf-8"))["polls"]:
        print(make(p))
