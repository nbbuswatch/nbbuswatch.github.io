"""Coastline: GSHHG full resolution (via basemap-data-hires), saved as coast.json.
24-hour time-lapse of every Keolis Region 8 bus on the Northern Beaches, from data/history/positions/<day>.csv.
Usage: python timelapse.py <repo> <day YYYY-MM-DD> <out.mp4> [--stills t1,t2,...]   (t = output seconds)
"""
import csv, gzip, json, math, os, random, subprocess, sys, collections, datetime as dt
import cairocffi as cairo
sys.path.insert(0, os.path.join(sys.argv[1], "tools"))
from PIL import Image, ImageDraw, ImageFont

REPO, DAY, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
D0 = dt.date.fromisoformat(DAY)
LONG_DAY = f"{D0:%A} {D0.day} {D0:%B}"
REF = sys.argv[sys.argv.index("--ref") + 1] if "--ref" in sys.argv else ""   # receipt ref, on the end card (11 Dec 2026)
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
    """Satellite-style base map: GSHHS full-res coastline (bundled as coast.json), bush-green land with texture,
    grey where stops are dense (suburbs), sandy shoreline, deep-water ocean. Drawn once."""
    import numpy as np, cv2
    rng = np.random.default_rng(7)
    def noise(scale, amp):
        n = rng.standard_normal((H // scale + 2, W // scale + 2)).astype(np.float32)
        return cv2.resize(n, (W, H), interpolation=cv2.INTER_CUBIC) * amp
    tex = noise(3, 0.5) + noise(12, 0.8) + noise(48, 1.0)
    sf = cairo.ImageSurface(cairo.FORMAT_A8, W, H); c = cairo.Context(sf)
    coast = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "coast.json")))
    for poly in coast:
        pts = [P(la, lo) for la, lo in poly["pts"]]
        c.move_to(*pts[0])
        for q in pts[1:]: c.line_to(*q)
        c.close_path()
    c.set_source_rgba(0, 0, 0, 1); c.fill()
    sf.flush()
    land = np.frombuffer(bytes(sf.get_data()), np.uint8).reshape(H, sf.get_stride())[:, :W].astype(np.float32) / 255
    urb = np.zeros((H, W), np.float32)
    for nm, la, lo in stops:
        x, y = P(la, lo)
        if 0 <= x < W and 0 <= y < H: urb[int(y), int(x)] += 1
    urb = cv2.GaussianBlur(urb, (0, 0), 18); urb = np.clip(urb / (np.percentile(urb[urb > 0], 85) + 1e-6), 0, 1) * land
    # distance from shore (water side) for depth shading
    shore = cv2.distanceTransform((land < 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    depth = np.clip(shore / 220, 0, 1)
    sea = np.dstack([18 - 10 * depth, 62 - 30 * depth, 92 - 34 * depth]) + tex[..., None] * 1.5
    veg = np.dstack([40 + 6 * tex, 62 + 9 * tex, 40 + 5 * tex])
    town = np.dstack([96 + 7 * tex, 98 + 7 * tex, 94 + 7 * tex])
    lnd = veg * (1 - urb[..., None] * 0.85) + town * (urb[..., None] * 0.85)
    img = sea * (1 - land[..., None]) + lnd * land[..., None]
    # sandy beaches / rocky shore: thin band just inside the coastline
    inner = cv2.distanceTransform((land >= 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    sand = ((inner > 0) & (inner < 3.2)).astype(np.float32)
    img = img * (1 - sand[..., None] * 0.7) + np.array([196, 180, 140]) * sand[..., None] * 0.7
    # shallow-water glow along the shore
    glow = np.exp(-shore / 10) * (land < 0.5)
    img += np.dstack([10 * glow, 40 * glow, 45 * glow])
    base = img

    def surf(arr, dot_rgba):
        arr = np.clip(arr, 0, 255).astype(np.uint8)
        rgba = np.dstack([arr[..., 2], arr[..., 1], arr[..., 0], np.full((H, W), 255, np.uint8)])   # cairo wants BGRA
        o = cairo.ImageSurface.create_for_data(bytearray(rgba.tobytes()), cairo.FORMAT_ARGB32, W, H, W * 4)
        c = cairo.Context(o)
        c.set_source_rgba(*dot_rgba)   # every stop as a faint light: road hint by day, street lights by night
        for nm, la, lo in stops:
            if LAT0 <= la <= LAT1 and LON0 <= lo <= LON1:
                x, y = P(la, lo); c.arc(x, y, 1.4, 0, 2 * math.pi); c.fill()
        return o
    day = surf(base * 0.95, (1, 1, 1, 0.10))
    night = surf(base * np.array([0.22, 0.27, 0.42]), (1, 0.85, 0.55, 0.45))
    warm = surf(base * np.array([1.0, 0.68, 0.45]) * 0.8 + np.array([40, 12, 0]), (1, 0.9, 0.7, 0.2))
    return day, night, warm


_th = 2 * math.pi * (D0.timetuple().tm_yday - 172) / 365   # Sydney sun times through the year (approx., AEDT/AEST ignored)
SUNRISE, SUNSET = 6 * 60 + 20 + 40 * math.cos(_th), 18 * 60 + 25 - 95 * math.cos(_th)
def light(t):
    """(night amount 0..1, golden-hour amount 0..1) for minute t of the day."""
    t = t % 1440
    def ramp(edge, inside_after):
        x = (t - edge) / 45
        return min(1, max(0, (-x if inside_after else x) + 0.5)) if True else 0
    night = 1.0
    if SUNRISE - 45 < t < SUNSET + 45:
        night = max(0, min(1, (SUNRISE + 25 - t) / 70)) if t < 12 * 60 else max(0, min(1, (t - (SUNSET - 25)) / 70))
    gold = max(0, 1 - abs(t - (SUNRISE + 15)) / 60, 1 - abs(t - (SUNSET - 15)) / 60) * 0.55
    return night, gold


BG_DAY, BG_NIGHT, BG_WARM = bg_surface()

def clock(t):
    h, m = int(t // 60) % 24, int(t % 60)
    return f"{(h % 12) or 12}:{m:02d}{'am' if h < 12 else 'pm'}"

PANELS = Image.new("RGBA", (W, H), (0, 0, 0, 0))
_pd = ImageDraw.Draw(PANELS)
_pd.rounded_rectangle((705, 255, 1060, 1440), 28, fill=(6, 16, 32, 175))
_pd.rectangle((0, 1525, W, H), fill=(6, 16, 32, 215))


def overlay(img, t, phase, k):
    img.alpha_composite(PANELS)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 210), fill=BLUE)
    d.text((60, 70), "NORTHERN BEACHES BUSES", font=F(44, "Black"), fill="white", anchor="lm")
    d.text((60, 150), f"Every bus, 24 hours · {D0:%a} {D0.day} {D0:%b %Y}", font=F(36, "SemiBold"), fill=(220, 232, 250), anchor="lm")
    x = 735
    d.text((x, 290), "TIME", font=F(26, "Bold"), fill=(150, 170, 200))
    nt, gd = light(t)
    sx, sy = 1010, 302
    if nt > 0.5:   # moon
        d.ellipse((sx - 16, sy - 16, sx + 16, sy + 16), fill=(235, 235, 210)); d.ellipse((sx - 8, sy - 22, sx + 22, sy + 8), fill=(6, 16, 32))
    else:          # sun, orange at golden hour
        col = (255, 170, 60) if gd > 0.3 else (255, 215, 80)
        d.ellipse((sx - 15, sy - 15, sx + 15, sy + 15), fill=col)
        for a_ in range(8):
            ang = a_ * math.pi / 4
            d.line((sx + 20 * math.cos(ang), sy + 20 * math.sin(ang), sx + 27 * math.cos(ang), sy + 27 * math.sin(ang)), fill=col, width=4)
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
        od.rounded_rectangle((60, 560, 1020, 1240), 36, fill=(255, 255, 255, int(255 * a)))
        A = lambda c: c + (int(255 * a),)
        od.text((W / 2, 650), LONG_DAY, font=F(56, "Black"), fill=A(NAVY), anchor="mm")
        rows = [(f"{n_trips:,}", "trips due"), (f"{len(cxl_times)}", "cancelled"), (f"{100 * len(cxl_times) / n_trips:.1f}%", "of trips cancelled")]
        for i, (v, l) in enumerate(rows):
            y = 770 + i * 120
            od.text((140, y), v, font=F(72, "Black"), fill=A((214, 45, 32) if i == 1 else (31, 95, 191) if i == 2 else NAVY), anchor="lm")
            od.text((420, y), l, font=F(40, "SemiBold"), fill=A(NAVY), anchor="lm")
        od.text((W / 2, 1130), "Follow for the daily numbers", font=F(42, "Bold"), fill=A((31, 95, 191)), anchor="mm")
        if REF:   # standard REF row, grey, last line inside the card
            od.line((120, 1172, 960, 1172), fill=A((220, 225, 232)), width=2)
            od.text((120, 1206), "REF", font=F(26, "SemiBold"), fill=A((120, 130, 145)), anchor="lm")
            od.text((960, 1206), REF, font=F(30, "Black"), fill=A((120, 130, 145)), anchor="rm")
        img.alpha_composite(ov)

def frame(k):
    ts = k / FPS
    if ts < HOOK_S: t, phase = 6 * 60 * ts / HOOK_S * 0 + 0, "hook"   # night-time map under the banner
    elif ts < HOOK_S + DAY_S: t, phase = (ts - HOOK_S) / DAY_S * DAY_END, "day"
    else: t, phase = DAY_END, "end"
    if phase == "hook": t = 7.5 * 60   # show the morning peak under the opening banner
    kk = k if phase != "end" else k - int((HOOK_S + DAY_S) * FPS)
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(sf)
    nt, gd = light(t)   # sky changes through the day: night, golden hour, daylight
    c.set_source_surface(BG_DAY); c.paint()
    if gd > 0: c.set_source_surface(BG_WARM); c.paint_with_alpha(gd)
    if nt > 0: c.set_source_surface(BG_NIGHT); c.paint_with_alpha(nt)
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

# random backing track: the Reel pack plus the soft "wheels on the bus" tune (11 Dec 2026)
tracks = [os.path.join(REPO, "assets/music", f) for f in os.listdir(os.path.join(REPO, "assets/music")) if f.endswith(".m4a")]
tracks += [os.path.join(REPO, "assets/music_special", f) for f in os.listdir(os.path.join(REPO, "assets/music_special")) if f.endswith(".m4a")]
track = random.choice(sorted(tracks))
tmp = OUT[:-4] + ".part.mp4"
try:
    from card_styles import _ffmpeg
    FF = _ffmpeg() or "ffmpeg"
except Exception:
    FF = "ffmpeg"
p = subprocess.Popen([FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                      "-stream_loop", "-1", "-i", track, "-af", f"afade=t=out:st={TOTAL - 1.5}:d=1.5",
                      "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                      "-shortest", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
for k in range(int(TOTAL * FPS)):
    p.stdin.write(frame(k).tobytes())
p.stdin.close()
if p.wait() == 0:
    os.replace(tmp, OUT); print("made", OUT, os.path.basename(track))
