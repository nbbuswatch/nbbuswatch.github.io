#!/usr/bin/env python3
"""Safest seat on the bus Reel (29 Dec 2026 Sydney): about 19 s with music, 9:16, Opal blue.

  python3 tools/manual/safest_seat_video.py <out.mp4> <cover.png> [music.m4a]     soft music, no voice
  python3 tools/manual/safest_seat_video.py <out.mp4> <cover.png> --voice <dir>   voice (vo_0.wav .. vo_4.wav), music low under it
  python3 tools/manual/safest_seat_video.py <out.mp4> <cover.png> --vofile <voice.mp3> <cuts>  one voice file, no music
  python3 tools/manual/safest_seat_video.py vo <dir>                              make the voice with ElevenLabs
                                                                                  (tools/voice.py, ELEVENLABS_API_KEY)
PREVIEW="1,5,9,13,17" saves PNG frames to /tmp and stops.

From the safest seat study (Dec 2026): standing passengers hurt about 3 times as often as seated ones (TRL/TfL
study of London bus CCTV); best is forward-facing, window seat, seat back close in front, on the raised rear
section; worst places to stand are the safety areas by the front and centre doors; side-facing seats and the back
row middle seat rate poorly. Floor plan is the owner's: wheelchair area with side-facing seats behind the driver,
forward-facing 2-seat priority seat behind the front door. Rough layout, not to scale.
Owner's rules: plain words, nothing that blames drivers or Keolis, never a driver, bus or single run.
With a voice, each part runs at least as long as its line (the scenes stretch to fit).
"""
import math, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, HERE)
from card_styles import F, fit, mix, card, bus, TICKET, NAVY, SITE, _ffmpeg   # noqa: E402
from PIL import Image, ImageDraw   # noqa: E402

# (planned seconds, banner, banner sub, voice line). Keep the voice lines short: the Reel should stay near 20 s.
PARTS = [
    (2.6, "Where's the safest seat on the bus?", None,
     "Where's the safest seat on the bus? Here's what the studies say."),
    (4.2, "Sit down if you can", "1",
     "Sit down if you can. People standing get hurt about three times as often as people sitting."),
    (4.2, "Face forward, up the back", "2",
     "Face forward, up the back, in a window seat with a seat back close in front of you."),
    (4.2, "Stay off the red areas by the doors", "3",
     "Stay out of the red areas by the doors, and stay seated till the bus stops."),
    (4.0, "Get seated before the bus moves", "Share it with someone who catches the bus",
     "Need a priority seat? Still use it. And share this with someone who catches the bus."),
]
VO_LINES = [p[3] for p in PARTS]

FPS = 30
W, H = 1080, 1920
t = TICKET[0]
GOOD, OKG, MID, POOR, BAD = "#2e9e3e", "#8cc152", "#f2b400", "#f07a1a", "#d62d20"
SEAT0 = "#b8c6d8"            # seat colour before it's rated
GREEN = "#008a17"


def ease(a):
    a = max(0.0, min(1.0, a))
    return 1 - (1 - a) ** 3


def fade(im, e):
    if e >= 1:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0, e))))
    return im


def _dur(path):
    out = subprocess.run([_ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True).stderr
    hh, mm, ss = out.split("Duration: ")[1].split(",")[0].split(":")
    return int(hh) * 3600 + int(mm) * 60 + float(ss)


# ---- card and the realistic bus interior (tools/manual/bus_interior.py) ----
CX0, CY0, CX1, CY1 = 80, 440, 940, 1400          # white card. Safe area for FB/Instagram Reels overlays:
                                                 # everything that matters sits in x 60-940, y 240-1460
CWD, CHT = CX1 - CX0, CY1 - CY0
NOTE_Y = CY1 - 52                                 # one-line note, bottom of the card
SC = 0.76                                         # bus layer scale at zoom 1 (fits the card with room for the note)
ZMAX = 1.8
HI = SC * ZMAX                                    # layers are drawn this big so zooming in stays sharp
from bus_interior import render, bus_xy, LW, LH   # noqa: E402
LAYERS = render(HI)
OFF = ((CWD / SC - LW) / 2, 6 / SC)               # layer position in the card, in zoom-1 layer units
CARD_MASK = Image.new("L", (CWD, CHT), 0)
ImageDraw.Draw(CARD_MASK).rounded_rectangle((0, 0, CWD - 1, CHT - 1), 48, fill=255)

# camera per part: (zoom, focus x, focus y in bus units); moves ease over the first 0.9 s of a part
CAM = [(1.0, 220, 470), (1.05, 220, 430), (1.74, 220, 610), (1.56, 150, 335), (1.0, 220, 470)]


def alpha_mul(im, e):
    if e >= 1:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0.0, e))))
    return im


def scene(levels):
    """card-size picture of the bus at hi res: base plus each highlight layer at its level (0..1)"""
    big = Image.new("RGBA", (int(CWD * ZMAX), int(CHT * ZMAX)), "white")
    ox, oy = int(OFF[0] * HI), int(OFF[1] * HI)
    lay = LAYERS["base"].copy()
    for name in ("front", "side", "poor", "red", "rear", "people"):
        e = levels.get(name, 0)
        if e > 0:
            lay.alpha_composite(alpha_mul(LAYERS[name], e))
    big.alpha_composite(lay, (ox, oy))
    return big


def camera(big, z, fx, fy):
    """crop the hi-res card around a bus point and scale it to the card. Returns the card image and a
    function mapping bus units to frame pixels (for callouts)."""
    lx, ly = bus_xy(fx, fy, 1.0)
    px, py = (lx + OFF[0]) * HI, (ly + OFF[1]) * HI          # focus in big-image pixels
    z = max(1.0, z)
    cw, ch = min(big.width, CWD * ZMAX / z), min(big.height, CHT * ZMAX / z)
    x0 = min(max(px - cw / 2, 0), big.width - cw)
    y0 = min(max(py - ch / 2, 0), big.height - ch)
    if z <= 1.0001:
        x0, y0 = 0, 0
    x0, y0 = max(0.0, x0), max(0.0, y0)
    img = big.resize((CWD, CHT), Image.LANCZOS, box=(x0, y0, min(big.width, x0 + cw), min(big.height, y0 + ch)))
    f = CWD / cw

    def to_frame(bx, by):
        qx, qy = bus_xy(bx, by, 1.0)
        return CX0 + ((qx + OFF[0]) * HI - x0) * f, CY0 + ((qy + OFF[1]) * HI - y0) * f
    return img, to_frame


def tag(fr, text, at, col, e):
    """label pill centred on a point"""
    if e <= 0:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f = F(34, "ExtraBold")
    tw = d.textlength(text, font=f)
    x, y = at
    y += (1 - e) * 14
    card(lay, (x - tw / 2 - 26, y - 30, x + tw / 2 + 26, y + 30), 30, col, 10, 4, 80)
    ImageDraw.Draw(lay).text((x, y), text, font=f, fill="white", anchor="mm")
    fr.alpha_composite(alpha_mul(lay, e))


def callout(fr, text, at, side="left", col=NAVY, e=1.0):
    """small label pill beside a point, with a short line to it"""
    if e <= 0:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f = F(30, "ExtraBold")
    tw = d.textlength(text, font=f)
    x, y = at
    if side == "left":
        bx1 = x - 26
        bx0 = max(CX0 + 14, bx1 - tw - 36)
    else:
        bx0 = x + 26
        bx1 = min(CX1 - 14, bx0 + tw + 36)
    d.rounded_rectangle((bx0, y - 28, bx1, y + 28), 28, fill=col)
    d.text(((bx0 + bx1) / 2, y), text, font=fit(d, text, "ExtraBold", 30, bx1 - bx0 - 30), fill="white", anchor="mm")
    d.line((bx1 if side == "left" else bx0, y, x, y), fill=col, width=5)
    d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=col, outline="white", width=3)
    fr.alpha_composite(alpha_mul(lay, e))


# ---- static base ----
base_img = Image.new("RGBA", (W, H), t["bg"])
bd = ImageDraw.Draw(base_img)
for y in range(0, W + H, 60):
    bd.line((0, y, y, 0), fill=mix(t["bg"], "#ffffff", .35), width=14)
card(base_img, (CX0, CY0, CX1, CY1), 48, "white", 20, 10, 60)   # the bus is pasted into it each frame
bd = ImageDraw.Draw(base_img)
_bt = "NORTHERN BEACHES BUS WATCH"
_bx = 540 - (bd.textlength(_bt, font=F(34, "Black")) + 90) / 2
bus(bd, _bx, 250, 22, NAVY, t["bg"], NAVY, None)
bd.text((_bx + 90, 268), _bt, font=F(34, "Black"), fill=NAVY, anchor="lm")
src = "Studies: London bus CCTV (TfL) · NSW crash data 2016-2025"
bd.text((540, 1438), src, font=fit(bd, src, "Bold", 28, 860), fill=NAVY, anchor="mm")
# below y 1460 the apps put the name, caption and buttons, so only the look carries on there
foot = "Typical single-deck bus · Illustration, not to scale · " + SITE
bd.text((540, 1880), foot, font=fit(bd, foot, "SemiBold", 22, 1000), fill=t["foot"], anchor="mm")


def top_banner(text, sub=None, col=GREEN):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bx0, by0, bx1, by1 = 80, 305, 940, 420
    d.rounded_rectangle((bx0, by0, bx1, by1), 24, fill=NAVY)
    d.rounded_rectangle((bx0, by0, bx0 + 24, by1), 12, fill=col)
    d.rectangle((bx0 + 12, by0, bx0 + 24, by1), fill=col)
    cx = (bx0 + 24 + bx1) / 2
    if sub:
        d.text((cx, by0 + 40), text, font=fit(d, text, "Black", 50, bx1 - bx0 - 80), fill="white", anchor="mm")
        d.text((cx, by0 + 88), sub, font=fit(d, sub, "Bold", 32, bx1 - bx0 - 80), fill="#bcd3f5", anchor="mm")
    else:
        d.text((cx, (by0 + by1) / 2), text, font=fit(d, text, "Black", 46, bx1 - bx0 - 80), fill="white", anchor="mm")
    return im


def step_banner(fr, num, txt, e):
    d = ImageDraw.Draw(fr)
    cy, off = 362, (1 - e) * 24
    d.rounded_rectangle((80, 305, 940, 420), 24, fill=mix(t["bg"], "#ffffff", .92))
    r = 34
    d.ellipse((108, cy - r + off, 108 + 2 * r, cy + r + off), fill=mix("#ffffff", t["acc"], e))
    d.text((108 + r, cy + off), num, font=F(38, "Black"), fill="white", anchor="mm")
    d.text((108 + 2 * r + 24, cy + off), txt, font=fit(d, txt, "Black", 48, 940 - 108 - 2 * r - 50),
           fill=mix("#ffffff", NAVY, e), anchor="lm")


def note(fr, txt, e, col=NAVY, dot=None):
    if e <= 0:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f = fit(d, txt, "ExtraBold", 36, 760 - (40 if dot else 0))
    tw = d.textlength(txt, font=f) + (44 if dot else 0)
    x = 540 - tw / 2
    yy = NOTE_Y + (1 - e) * 16
    card(lay, (x - 30, yy - 38, x + tw + 30, yy + 38), 38, "white", 12, 5, 70)
    d = ImageDraw.Draw(lay)
    if dot:
        d.ellipse((x, yy - 15, x + 30, yy + 15), fill=dot)
        x += 44
    d.text((x, yy), txt, font=f, fill=col, anchor="lm")
    fr.alpha_composite(fade(lay, e))


def stat_card(e):
    """step 1: standing v sitting bars"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, x1 = 140, 880
    y0 = 680 + (1 - ease(e)) * 50
    y1 = y0 + 430
    card(lay, (x0, y0, x1, y1), 34, "white", 18, 8, 80)
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((x0, y0, x1, y1), 34, outline=t["acc"], width=6)
    d.text((540, y0 + 62), "How often riders got hurt", font=F(38, "Black"), fill=NAVY, anchor="mm")
    grow = ease((e - .25) / .6)
    for k, (lab, val, col) in enumerate((("Sitting", 1, GOOD), ("Standing", 3, BAD))):
        yy = y0 + 150 + k * 120
        d.text((x0 + 40, yy), lab, font=F(36, "ExtraBold"), fill=NAVY, anchor="lm")
        bx0, bmax = x0 + 230, x1 - 150
        d.rounded_rectangle((bx0, yy - 30, bmax, yy + 30), 30, fill="#edf0f4")
        ww = (bmax - bx0) * val / 3 * grow
        if ww > 60:
            d.rounded_rectangle((bx0, yy - 30, bx0 + ww, yy + 30), 30, fill=col)
        d.text((bmax + 20, yy), "1x" if val == 1 else "3x", font=F(44, "Black"), fill=col, anchor="lm")
    d.text((540, y1 - 46), "TfL study of London bus CCTV", font=F(26, "SemiBold"), fill="#5f7380", anchor="mm")
    return fade(lay, ease(e * 2.5))


def cta_card(e):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((CX0, CY0, CX1, CY1), 48, fill=(15, 39, 71, int(150 * e)))
    x0, x1 = 125, 895
    ph = 720
    y0 = (CY0 + CY1 - ph) / 2 + (1 - e) * 60
    d.rounded_rectangle((x0, y0, x1, y0 + ph), 34, fill=(255, 255, 255, int(255 * e)))
    rows = [("SIT", "Standing: hurt about 3x as often", GOOD),
            ("BEST SEAT", "Forward-facing, up the back, window", GOOD),
            ("AVOID", "Red door areas, back row middle", BAD),
            ("PRIORITY SEATS", "Need one? Still use it", t["acc"])]
    y = y0 + 70
    for lab, val, col in rows:
        d.text((x0 + 45, y), lab, font=F(28, "Black"), fill=mix("#ffffff", col, e), anchor="lm")
        d.text((x0 + 45, y + 50), val, font=fit(d, val, "ExtraBold", 40, x1 - x0 - 90),
               fill=mix("#ffffff", NAVY, e), anchor="lm")
        y += 155
    return lay


HOOK_IMG = top_banner(PARTS[0][1])
CTA_IMG = top_banner(PARTS[4][1], PARTS[4][2], t["acc"])


def timeline(durs):
    s, out = 0.0, []
    for d in durs:
        out.append(s)
        s += d
    return out, s


DURS = [p[0] for p in PARTS]
VOICE = None
VOFILE = None
VO_LEAD = 0.25
if len(sys.argv) > 1 and sys.argv[1] == "vo":
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    from voice import say
    for i, line in enumerate(VO_LINES):
        mp3 = os.path.join(out, f"vo_{i}.mp3")
        if not say(line, mp3):
            sys.exit(1)
        subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-i", mp3, os.path.join(out, f"vo_{i}.wav")], check=True)
        print(i, "ok")
    sys.exit(0)

OUT, COVER = sys.argv[1], sys.argv[2]
MUSIC = os.path.join(REPO, "assets", "music", "soft05.m4a")
if len(sys.argv) > 4 and sys.argv[3] == "--voice":
    VOICE = sys.argv[4]
    vd = [_dur(os.path.join(VOICE, f"vo_{k}.wav")) for k in range(len(PARTS))]
    DURS = [max(DURS[k], vd[k] + (0.6 if k == 0 else 0.5)) for k in range(len(PARTS))]
    DURS[-1] = max(DURS[-1], vd[-1] + 1.2)
elif len(sys.argv) > 3 and sys.argv[3] == "--vofile":
    # one ready-made voice file (owner's ElevenLabs "Oscar - Natural Australian" take, 28 Dec), no music.
    # argv: --vofile <file> <part starts after the first, comma separated, seconds> ; voice starts at VO_LEAD
    VOFILE = sys.argv[4]
    cuts = [0.0] + [float(x) for x in sys.argv[5].split(",")]
    end = VO_LEAD + _dur(VOFILE) + 1.2
    DURS = [b - a for a, b in zip(cuts, cuts[1:] + [end])]
elif len(sys.argv) > 3:
    MUSIC = sys.argv[3]
STARTS, SECS = timeline(DURS)
SECS = round(SECS, 2)
N = int(FPS * SECS)


def cam_at(k, u):
    z1, x1, y1 = CAM[k]
    z0, x0, y0 = CAM[k - 1] if k else CAM[0]
    e = ease(u / .9) if k else 1.0
    e = e * e * (3 - 2 * e)
    return z0 + (z1 - z0) * e, x0 + (x1 - x0) * e, y0 + (y1 - y0) * e


def frame(i):
    T = i / FPS
    k = max(j for j, s in enumerate(STARTS) if T >= s)
    u = T - STARTS[k]                    # seconds into this part
    D = DURS[k]
    fr = base_img.copy()
    pulse = (1 + math.sin(T * 6.0)) / 2
    lv = {}
    if k == 1:
        lv = {"people": ease(u / .4)}
    elif k == 2:
        lv = {"rear": ease((u - .5) / .6)}
    elif k == 3:
        lv = {"rear": 1, "red": ease((u - .4) / .5) * (.82 + .18 * pulse), "side": ease((u - 1.2) / .6),
              "poor": ease((u - 1.2) / .6), "front": ease((u - 1.2) / .6)}
    elif k == 4:
        lv = {"rear": 1, "red": 1, "side": 1, "poor": 1, "front": 1}
    img, to_frame = camera(scene(lv), *cam_at(k, u))
    fr.paste(img, (CX0, CY0), CARD_MASK)
    if k == 0:
        callout(fr, "Driver", to_frame(372, 100), "right", "#5a6b7d", ease((u - .5) / .4))
        callout(fr, "Doors", to_frame(-4, 115), "left", "#5a6b7d", ease((u - .7) / .4))
        note(fr, "What the injury studies and crash data say", ease((u - .3) / .4))
    if k == 1:
        fr.alpha_composite(stat_card(u / 1.2))
        note(fr, "Most injuries: braking, pulling out, turning", ease((u - 1.0) / .4))
    if k == 2:
        tag(fr, "Raised rear section", to_frame(216, 728), GOOD, ease((u - 1.1) / .4))
        note(fr, "Face forward, seat back close in front", ease((u - .9) / .4), dot=GOOD)
    if k == 3:
        callout(fr, "Front door", to_frame(-6, 115), "left", BAD, ease((u - .7) / .4))
        callout(fr, "Centre door", to_frame(-6, 525), "left", BAD, ease((u - .9) / .4))
        note(fr, "Wait seated until the bus stops", ease((u - 1.6) / .4), dot=BAD)
    if k == 4:
        fr.alpha_composite(cta_card(ease(u / .5)))
    if k == 0:
        fr.alpha_composite(fade(HOOK_IMG, min(1.0, (D - u) / .25)))
    elif k < 4:
        step_banner(fr, PARTS[k][2], PARTS[k][1], ease(u / .3))
    else:
        fr.alpha_composite(fade(CTA_IMG, u / .15))
    return fr


def cover_frame():
    fr = base_img.copy()
    img, to_frame = camera(scene({"rear": 1, "red": 1, "side": 1, "poor": 1, "front": 1}), *CAM[0])
    fr.paste(img, (CX0, CY0), CARD_MASK)
    callout(fr, "Best", to_frame(446, 791), "right", GOOD)
    callout(fr, "Worst", to_frame(-6, 525), "left", BAD)
    note(fr, "Green is best. Red is worst.", 1)
    fr.alpha_composite(HOOK_IMG)
    return fr


if os.environ.get("PREVIEW"):
    for sec in os.environ["PREVIEW"].split(","):
        frame(int(float(sec) * FPS)).convert("RGB").save(f"/tmp/ss_{sec}.png")
    cover_frame().convert("RGB").save("/tmp/ss_cover.png")
    print("parts start", [round(s, 2) for s in STARTS], "length", SECS)
    sys.exit()

exe = _ffmpeg()
with tempfile.TemporaryDirectory() as tmp:
    for i in range(N):
        frame(i).convert("RGB").save(os.path.join(tmp, f"f{i:04d}.png"), compress_level=1)
    cover_frame().convert("RGB").save(COVER, "PNG", optimize=True)
    if VOICE:
        ins, parts = [], []
        for k, at in enumerate(STARTS):
            ins += ["-i", os.path.join(VOICE, f"vo_{k}.wav")]
            parts.append(f"[{k}:a]adelay={int((at + (0.3 if k == 0 else 0.15)) * 1000)}:all=1[a{k}]")
        n = len(STARTS)
        ins += ["-stream_loop", "-1", "-i", MUSIC]                     # soft music well under the voice
        parts.append(f"[{n}:a]volume=0.16,atrim=0:{SECS},afade=t=in:d=0.4,afade=t=out:st={SECS - 1.6}:d=1.6[m]")
        mixf = ";".join(parts) + ";" + "".join(f"[a{k}]" for k in range(n)) + \
            f"amix=inputs={n}:normalize=0,apad,atrim=0:{SECS},loudnorm=I=-15:TP=-1.5:LRA=11[v];" \
            f"[v][m]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.9,aresample=48000[out]"
        audio = os.path.join(tmp, "voice.wav")
        subprocess.run([exe, "-y", "-loglevel", "error", *ins, "-filter_complex", mixf, "-map", "[out]", audio],
                       check=True)
        af = []
    elif VOFILE:
        audio = os.path.join(tmp, "voice.wav")
        subprocess.run([exe, "-y", "-loglevel", "error", "-i", VOFILE, "-af",
                        f"adelay={int(VO_LEAD * 1000)}:all=1,apad,atrim=0:{SECS},loudnorm=I=-15:TP=-1.5:LRA=11,"
                        "aresample=48000", "-ac", "2", audio], check=True)
        af = []
    else:
        audio = MUSIC
        af = ["-af", f"volume=0.8,afade=t=in:d=0.4,afade=t=out:st={SECS - 1.6}:d=1.6"]
    subprocess.run([exe, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "f%04d.png"),
                    "-i", audio, "-map", "0:v", "-map", "1:a", *af,
                    "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high", "-r", str(FPS),
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", str(SECS), "-movflags", "+faststart", OUT], check=True)
print("made", OUT, SECS, "s")
