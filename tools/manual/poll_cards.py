"""Bus Watch poll cards (8 Dec 2026), standard hand-made ticket layout. One card per poll in
data/social/polls.json: question as title, how to vote as subtitle, DAY & TIME, one row per option, REF last.
Run: python tools/manual/poll_cards.py  -> data/social/copies/<ref>.png"""
import json, sys, textwrap
sys.path.insert(0, 'tools')
from card_styles import *
from PIL import Image, ImageDraw

DAYTIME = "Tue 8 Dec 2026 · 7:55am"
COL = {"LIKE": "#1877f2", "LOVE": "#f33e58", "WOW": "#f7b125", "HAHA": "#f7b125", "SAD": "#f7b125",
       "ANGRY": "#e9710f", "CARE": "#f7b125"}
NAME = {"LIKE": "LIKE", "LOVE": "LOVE", "WOW": "WOW", "HAHA": "HAHA", "SAD": "SAD", "ANGRY": "ANGRY", "CARE": "CARE"}


def make(p):
    t = TICKET[0]; W, H = 1080, 1350
    im = Image.new("RGBA", (W, H), t["bg"]); dr = ImageDraw.Draw(im)
    for y in range(0, W + H, 60): dr.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
    x0, y0, x1, y1 = 60, 50, 1020, 1205
    card(im, (x0, y0, x1, y1), 36, t["paper"], 22, 10, 60); dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((x0, y0, x1, y0 + 110), 36, fill=t["acc"]); dr.rectangle((x0, y0 + 60, x1, y0 + 110), fill=t["acc"])
    bus(dr, x0 + 45, y0 + 33, 30, "white", t["acc"], "white", None)
    dr.text((x0 + 130, y0 + 55), "NORTHERN BEACHES BUSES", font=F(38, "Black"), fill="white", anchor="lm")
    dr.rounded_rectangle((x1 - 190, y0 + 30, x1 - 40, y0 + 80), 25, fill="white")
    dr.text((x1 - 115, y0 + 55), "POLL", font=F(28, "Black"), fill=t["acc"], anchor="mm")
    lines = textwrap.wrap(p["question"], 24)
    y = y0 + 170
    for ln in lines:
        dr.text((540, y), ln, font=F(56, "Black"), fill=NAVY, anchor="mm"); y += 66
    keys = [o.get("key", "") for o in p["options"]]
    numbered = all(k.isdigit() and len(k) == 1 for k in keys)
    if p["mode"] == "reactions":
        sub = "Vote with a reaction on the post"
    elif numbered:
        sub = "Comment " + ", ".join(keys[:-1]) + " or " + keys[-1] + " on the post"
    else:
        sub = "Comment your route number on the post"
    dr.text((540, y + 10), sub, font=F(32, "SemiBold"), fill=GREY, anchor="mm")
    y += 55
    dr.line((x0 + 50, y, x1 - 50, y), fill=mix(t["paper"], NAVY, .15), width=3); y += 50

    def row(l, v, c=NAVY, s=40, dot=None, num=None):
        nonlocal y
        lx = x0 + 50
        if num:
            dr.ellipse((lx, y - 30, lx + 60, y + 30), fill=t["acc"])
            dr.text((lx + 30, y), num, font=F(38, "Black"), fill="white", anchor="mm")
            dr.text((x1 - 50, y), v, font=fit(dr, v, "Black", s, 720), fill=c, anchor="rm"); y += 84
            return
        if dot:
            dr.ellipse((lx, y - 16, lx + 32, y + 16), fill=dot); lx += 46
        dr.text((lx, y), l, font=F(30, "Bold"), fill=t["muted"], anchor="lm")
        dr.text((x1 - 50, y), v, font=fit(dr, v, "Black", s, 600), fill=c, anchor="rm"); y += 76
    row("DAY & TIME", DAYTIME)
    dr.line((x0 + 50, y - 25, x1 - 50, y - 25), fill=mix(t["paper"], NAVY, .15), width=3); y += 10
    if p["mode"] == "reactions":
        for o in p["options"]:
            row(NAME[o["reaction"]], o["label"], NAVY, 38, COL[o["reaction"]])
    elif numbered:
        for o in p["options"]:
            row("", o["label"], NAVY, 40, num=o["key"])
        row("ONE VOTE EACH", "Your latest comment counts", GREY, 34)
    else:
        row("HOW", "Comment e.g. 199, B1, 155")
        row("ONE VOTE EACH", "Your latest comment counts")
    dr.line((x0 + 50, y - 25, x1 - 50, y - 25), fill=mix(t["paper"], NAVY, .15), width=3); y += 10
    row("RESULTS", "Posted here when it closes", GREY, 34)
    row("REF", p["ref"], t["muted"], 34)
    foot = "Northern Beaches bus network (Keolis Region 8) · Poll of Page followers, not a survey"
    dr.text((540, 1245), foot, font=fit(dr, foot, "SemiBold", 26, 980), fill=t["foot"], anchor="mm")
    dr.text((540, 1295), "nbbuswatch.github.io", font=F(34, "Black"), fill=NAVY, anchor="mm")
    out = f"data/social/copies/{p['ref']}.png"
    im.convert("RGB").save(out); return out


if __name__ == "__main__":
    for p in json.load(open("data/social/polls.json", encoding="utf-8"))["polls"]:
        print(make(p))
