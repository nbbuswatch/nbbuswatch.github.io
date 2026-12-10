"""24-hour time-lapse of every Keolis Region 8 bus on the Northern Beaches, from data/history/positions/<day>.csv.
Usage: python timelapse.py <repo> <day YYYY-MM-DD> <out.mp4> [--stills t1,t2,...]   (t = output seconds)
"""
import csv, gzip, json, math, os, random, subprocess, sys, collections, datetime as dt
import cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont

REPO, DAY, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
STILLS = [float(x) for x in sys.argv[sys.argv.index("--stills") + 1].split(",")] if "--stills" in sys.argv else None
W, H, FPS = 1080, 1920, 30
HOOK_S, DAY_S, END_S = 2.5, 24.0, 4.5
TOTAL = HOOK_S + DAY_S + END_S
NAVY, BLUE, BG = (15, 39, 71), (31, 95, 191), (10, 22, 40)
DEPOT_COL = {"Brookvale": (255, 196, 61), "Mona Vale": (64, 214, 160), "North Sydney": (120, 178, 255)}
FONTS = os.path.join(REPO, "fonts")
_f = {}
def F(s, w="Bold"):
    if (s, w) not in _f:
        _f[(s, w)] = ImageFont.truetype(os.path.join(FONTS, f"Inter-{w}.otf"), s)
    return _f[(s, w)]

def ms(h):
    p = h.split(":"); return int(p[0]) * 60 + int(p[1]) + (int(p[2]) / 60 if len(p) > 2 else 0)
def dist(a, b):
    return math.hypot((a[0] - b[0]) * 111e3, (a[1] - b[1]) * 111e3 * math.cos(math.radians(a[0])))

# ---- data ----
pos = collections.defaultdict(list)
depot = {}
for r in csv.DictReader(open(os.path.join(REPO, "data/history/positions", f"{DAY}.csv"))):
    pos[r["bus"]].append((ms(r["time"]), float(r["lat"]), float(r["lon"])))
    depot[r["bus"]] = r["depot"]
for b in pos: pos[b].sort()
trips = list(csv.DictReader(gzip.open(os.path.join(REPO, "data/history/trips", f"{DAY}.csv.gz"), "rt")))
cxl_times = sorted(ms(t["start"]) for t in trips if t["cancelled"] != "0")
n_trips = len(trips)
DAY_END = max(1440, (max(cxl_times) + 2) if cxl_times else 1440)   # trips after midnight belong to this service day
stops = json.load(open(os.path.join(REPO, "data/stops.json")))["stops"]
stop_at = {}
for nm, la, lo in stops:
    stop_at.setdefault(nm, (la, lo))
# cancelled trips: a red pulse at the trip's first stop when it was due
drops = sorted((ms(t["start"]), 0, *stop_at[t["first_stop"]], t["route"]) for t in trips
               if t["cancelled"] != "0" and t["first_stop"] in stop_at)

# ---- map projection ----
LAT0, LAT1, LON0, LON1 = -33.878, -33.585, 151.168, 151.345
MX0, MY0, MH = 60, 250, 1270
KX = math.cos(math.radians(-33.73))
MW = MH * (LON1 - LON0) * KX / (LAT1 - LAT0)
def P(lat, lon):
    return MX0 + (lon - LON0) * KX / ((LON1 - LON0) * KX) * MW, MY0 + (LAT1 - lat) / (LAT1 - LAT0) * MH

def at(s, t):
    """Interpolated (lat, lon) of a bus at minute t, or None if it isn't tracked then."""
    lo, hi = 0, len(s)
    while lo < hi:
        m = (lo + hi) // 2
        if s[m][0] <= t: lo = m + 1
        else: hi = m
    i = lo - 1
    if i < 0: return None
    a = s[i]
    if t - a[0] > 7: return None
    if i + 1 < len(s) and s[i + 1][0] - a[0] <= 12:
        b = s[i + 1]; f = (t - a[0]) / (b[0] - a[0])
        return a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f
    return a[1], a[2]

# buses on the road through the day (for the strip chart)
CH = [sum(1 for s in pos.values() if at(s, m) is not None) for m in range(0, 1440, 6)]

# ---- static background (cairo) ----
def bg_surface():
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(sf)
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, 12/255, 28/255, 52/255); g.add_color_stop_rgb(1, 6/255, 14/255, 28/255)
    c.set_source(g); c.paint()
    c.set_source_rgba(0.55, 0.68, 0.85, 0.22)
    for nm, la, lo in stops:
        if LAT0 <= la <= LAT1 and LON0 <= lo <= LON1:
            x, y = P(la, lo); c.arc(x, y, 1.6, 0, 2 * math.pi); c.fill()
    return sf
BG = bg_surface()

def clock(t):
    h, m = int(t // 60) % 24, int(t % 60)
    return f"{(h % 12) or 12}:{m:02d}{'am' if h < 12 else 'pm'}"

def overlay(img, t, phase, k):
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 210), fill=BLUE)
    d.text((60, 70), "NORTHERN BEACHES BUSES", font=F(44, "Black"), fill="white", anchor="lm")
    d.text((60, 150), "Every bus, 24 hours · Thu 10 Dec 2026", font=F(36, "SemiBold"), fill=(220, 232, 250), anchor="lm")
    x = 735
    d.text((x, 290), "TIME", font=F(26, "Bold"), fill=(150, 170, 200))
    d.text((x, 322), clock(t), font=F(78, "Black"), fill="white")
    on = sum(1 for s in pos.values() if at(s, t) is not None)
    nc = sum(1 for c in cxl_times if c <= t)
    for i, (lab, val, col) in enumerate([("BUSES ON THE ROAD", f"{on}", (255, 255, 255)),
                                         ("TRIPS CANCELLED", f"{nc}", (255, 90, 80))]):
        y = 470 + i * 160
        d.text((x, y), lab, font=F(26, "Bold"), fill=(150, 170, 200))
        d.text((x, y + 32), val, font=F(84, "Black"), fill=col)
    d.text((x, 800), "DEPOT", font=F(26, "Bold"), fill=(150, 170, 200))
    for i, (nm, col) in enumerate(DEPOT_COL.items()):
        y = 850 + i * 52
        d.ellipse((x, y - 12, x + 24, y + 12), fill=col); d.text((x + 40, y), nm, font=F(32, "SemiBold"), fill="white", anchor="lm")
    y = 1030
    d.ellipse((x, y - 14, x + 28, y + 14), outline=(255, 90, 80), width=4)
    d.text((x + 40, y), "Trip cancelled", font=F(32, "SemiBold"), fill="white", anchor="lm")
    d.text((x + 40, y + 40), "(where it starts)", font=F(26, "SemiBold"), fill=(150, 170, 200), anchor="lm")
    # latest cancellations, newest first
    recent = [dd for dd in drops if dd[0] <= t][-5:][::-1]
    if recent:
        d.text((x, 1150), "LATEST CANCELLED", font=F(24, "Bold"), fill=(150, 170, 200))
        for i, dd in enumerate(recent):
            d.text((x, 1190 + i * 44), f"{clock(dd[0])}  Route {dd[4]}", font=F(30, "SemiBold"),
                   fill=(255, 140, 130) if i == 0 else (200, 210, 225))
    # strip chart: buses on the road over the day
    cx0, cx1, cy0, cy1 = 60, 1020, 1580, 1760
    d.text((cx0, cy0 - 30), "BUSES ON THE ROAD THROUGH THE DAY", font=F(24, "Bold"), fill=(150, 170, 200), anchor="lm")
    mx = max(CH)
    pts = [(cx0 + i / (len(CH) - 1) * (cx1 - cx0), cy1 - v / mx * (cy1 - cy0)) for i, v in enumerate(CH)]
    d.polygon([(cx0, cy1)] + pts + [(cx1, cy1)], fill=(31, 95, 191))
    d.line(pts, fill=(120, 178, 255), width=3)
    for hh, lab in ((0, "12am"), (6, "6am"), (12, "12pm"), (18, "6pm"), (24, "12am")):
        xx = cx0 + hh / 24 * (cx1 - cx0)
        d.text((xx, cy1 + 26), lab, font=F(22, "SemiBold"), fill=(150, 170, 200), anchor="mm")
    xc = cx0 + min(t, 1440) / 1440 * (cx1 - cx0)
    d.line((xc, cy0 - 5, xc, cy1), fill="white", width=4)
    foot = "Northern Beaches bus network (Keolis Region 8) · School & charter excluded · Data: TfNSW"
    d.text((W / 2, 1840), foot, font=F(24, "SemiBold"), fill=(150, 170, 200), anchor="mm")
    d.text((W / 2, 1885), "nbbuswatch.github.io", font=F(34, "Black"), fill="white", anchor="mm")
    if phase == "hook":   # opening banner
        a = 1.0 if k < HOOK_S * FPS - 12 else max(0, (HOOK_S * FPS - k) / 12)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        od.rounded_rectangle((60, 640, 1020, 1060), 36, fill=(31, 95, 191, int(235 * a)))
        od.text((W / 2, 760), "Watch every Beaches bus", font=F(68, "Black"), fill=(255, 255, 255, int(255 * a)), anchor="mm")
        od.text((W / 2, 850), "for 24 hours", font=F(68, "Black"), fill=(255, 255, 255, int(255 * a)), anchor="mm")
        od.text((W / 2, 960), "and every trip that was cancelled", font=F(40, "SemiBold"), fill=(255, 210, 230, int(255 * a)), anchor="mm")
        img.alpha_composite(ov)
    if phase == "end":
        a = min(1, k / 15)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        od.rounded_rectangle((60, 560, 1020, 1240), 36, fill=(255, 255, 255, int(245 * a)))
        A = lambda c: c + (int(255 * a),)
        od.text((W / 2, 650), "Thursday 10 December", font=F(56, "Black"), fill=A(NAVY), anchor="mm")
        rows = [(f"{n_trips:,}", "trips due"), (f"{len(cxl_times)}", "cancelled"), (f"{100 * len(cxl_times) / n_trips:.1f}%", "of trips cancelled")]
        for i, (v, l) in enumerate(rows):
            y = 770 + i * 120
            od.text((140, y), v, font=F(72, "Black"), fill=A((214, 45, 32) if i == 1 else (31, 95, 191) if i == 2 else NAVY), anchor="lm")
            od.text((420, y), l, font=F(40, "SemiBold"), fill=A(NAVY), anchor="lm")
        od.text((W / 2, 1150), "Follow for the daily numbers", font=F(42, "Bold"), fill=A((31, 95, 191)), anchor="mm")
        img.alpha_composite(ov)

def frame(k):
    ts = k / FPS
    if ts < HOOK_S: t, phase = 6 * 60 * ts / HOOK_S * 0 + 0, "hook"   # night-time map under the banner
    elif ts < HOOK_S + DAY_S: t, phase = (ts - HOOK_S) / DAY_S * DAY_END, "day"
    else: t, phase = DAY_END, "end"
    if phase == "hook": t = 7.5 * 60   # show the morning peak under the opening banner
    kk = k if phase != "end" else k - int((HOOK_S + DAY_S) * FPS)
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(sf)
    c.set_source_surface(BG); c.paint()
    # lost-tracking markers: ring at the spot, grows and fades over ~40 min of the day
    for t0, t1, la, lo, b in drops:
        age = t - t0
        if 0 <= age <= 45:
            x, y = P(la, lo); f = age / 45
            c.set_source_rgba(1, 0.33, 0.3, 0.95 * (1 - f)); c.set_line_width(4)
            c.arc(x, y, 8 + 30 * f, 0, 2 * math.pi); c.stroke()
            c.set_source_rgba(1, 0.33, 0.3, 0.9 * (1 - f)); c.arc(x, y, 5, 0, 2 * math.pi); c.fill()
    for b, s in pos.items():
        col = DEPOT_COL.get(depot[b], (220, 220, 220))
        for lag, al, rad in ((6, 0.18, 3), (3, 0.35, 3.5), (0, 1.0, 5.5)):
            p = at(s, t - lag)
            if p is None: continue
            x, y = P(*p)
            if lag == 0:
                c.set_source_rgba(col[0] / 255, col[1] / 255, col[2] / 255, 0.25); c.arc(x, y, 11, 0, 2 * math.pi); c.fill()
            c.set_source_rgba(col[0] / 255, col[1] / 255, col[2] / 255, al); c.arc(x, y, rad, 0, 2 * math.pi); c.fill()
    sf.flush()
    img = Image.frombuffer("RGBA", (W, H), bytes(sf.get_data()), "raw", "BGRA", 0, 1).copy()
    overlay(img, t, phase, kk)
    return img.convert("RGB")

if STILLS:
    for s_ in STILLS:
        frame(int(s_ * FPS)).save(f"{OUT}_{s_:.1f}.jpg", quality=90)
    print("drops", len(drops), "cancelled", len(cxl_times), "max on road", max(CH))
    sys.exit()

music = sorted(f for f in os.listdir(os.path.join(REPO, "assets/music")) if f.endswith(".m4a"))
track = os.path.join(REPO, "assets/music", random.choice(music))
tmp = OUT[:-4] + ".part.mp4"
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                      "-stream_loop", "-1", "-i", track, "-af", f"afade=t=out:st={TOTAL - 1.5}:d=1.5",
                      "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                      "-shortest", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
for k in range(int(TOTAL * FPS)):
    p.stdin.write(frame(k).tobytes())
p.stdin.close()
if p.wait() == 0:
    os.replace(tmp, OUT); print("made", OUT, os.path.basename(track))
