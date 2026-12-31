"""Christmas versions of the Bus Watch icons: Santa hat on the bus, fairy lights on the stripe, light snow.
Usage: python tools/xmas/make_icons.py icons/normal icons/xmas"""
import sys, random, math
from PIL import Image, ImageDraw, ImageFilter

SRC, OUT = sys.argv[1], sys.argv[2]
S = 4  # supersample

def bez(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        a = (1-t)**3; b = 3*(1-t)**2*t; c = 3*(1-t)*t*t; d = t**3
        pts.append((a*p0[0]+b*p1[0]+c*p2[0]+d*p3[0], a*p0[1]+b*p1[1]+c*p2[1]+d*p3[1]))
    return pts

def overlay(size=512, k=1.0, ox=0.0, oy=0.0, bus_mask=None):
    """Draw at icon-512 coordinates; k/ox/oy map them for the maskable layout."""
    W = size * S
    ov = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    m = lambda x, y: ((ox + x * k) * S, (oy + y * k) * S)
    r = lambda v: v * k * S
    # snow in the sky (fixed seed so the icon never changes between runs)
    rnd = random.Random(25)
    flakes = 0
    while flakes < 16:
        x, y = rnd.uniform(14, 498), rnd.uniform(10, 390)
        if 92 < x < 420 and 0 < y < 420:   # keep clear of the bus and hat
            continue
        rad = rnd.choice([3.5, 4.5, 5.5, 7])
        a = rnd.choice([150, 190, 230])
        cx, cy = m(x, y)
        d.ellipse([cx - r(rad), cy - r(rad), cx + r(rad), cy + r(rad)], fill=(255, 255, 255, a))
        flakes += 1
    # fairy lights along the yellow stripe (y ~287 in icon-512, bus x 128..384)
    wire = [m(x, 286 + 7 * math.sin((x - 128) / 256 * math.pi * 4)) for x in range(132, 381, 2)]
    d.line(wire, fill=(30, 60, 40, 255), width=int(r(3)))
    cols = [(239, 68, 68), (34, 197, 94), (250, 204, 21), (59, 130, 246)]
    for i, x in enumerate(range(146, 380, 26)):
        y = 286 + 7 * math.sin((x - 128) / 256 * math.pi * 4) + 9
        cx, cy = m(x, y)
        c = cols[i % 4]
        d.ellipse([cx - r(10), cy - r(10), cx + r(10), cy + r(10)], fill=c + (70,))   # glow
        d.ellipse([cx - r(6), cy - r(7.5), cx + r(6), cy + r(7.5)], fill=c + (255,))
    # Santa hat on the roof, leaning right, pom-pom clear of the red dot
    red, shade = (214, 40, 40, 255), (170, 24, 30, 255)
    left = bez((150, 80), (165, 30), (215, -4), (280, 6))
    top = bez((280, 6), (318, 12), (338, 30), (340, 56))
    inner = bez((324, 50), (318, 36), (300, 30), (292, 74))
    cone = left + top + inner + [(300, 74)]
    d.polygon([m(*p) for p in cone], fill=red)
    # a soft fold for depth
    fold = bez((190, 72), (200, 40), (225, 22), (262, 16)) + bez((262, 16), (232, 30), (214, 50), (208, 74))
    d.polygon([m(*p) for p in fold], fill=(236, 72, 66, 255))
    # white fur band, slightly tilted
    band = []
    for t in range(0, 41):
        x = 134 + t * (186 / 40)
        band.append((x, 78 - (x - 134) * 0.07))
    for t in range(40, -1, -1):
        x = 134 + t * (186 / 40)
        band.append((x, 108 - (x - 134) * 0.07))
    d.polygon([m(*p) for p in band], fill=(250, 250, 250, 255))
    # rounded ends of the band
    for (x, y) in [(134, 93), (320, 80)]:
        cx, cy = m(x, y)
        d.ellipse([cx - r(15), cy - r(15), cx + r(15), cy + r(15)], fill=(250, 250, 250, 255))
    # pom-pom
    cx, cy = m(340, 62)
    d.ellipse([cx - r(20), cy - r(20), cx + r(20), cy + r(20)], fill=(252, 252, 252, 255))
    # light grey edge on fur so it reads against the white bus
    edge = ov.split()[3]
    return ov.resize((size, size), Image.LANCZOS)

def outline_fur(img_ov):
    return img_ov

def make(name, size, maskable=False):
    base = Image.open(f"{SRC}/{'maskable-512' if maskable else 'icon-512'}.png").convert("RGBA")
    if maskable:
        ov = overlay(512, 0.828, 150 - 128 * 0.828, 117 - 85 * 0.828)
    else:
        ov = overlay(512)
    # thin shadow under the hat/fur so white-on-white edges show
    a = ov.split()[3]
    sh = Image.new("RGBA", ov.size, (0, 10, 40, 0))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(v * 0.45)))
    out = Image.alpha_composite(base, sh)
    out = Image.alpha_composite(out, ov).convert("RGB")
    if size != 512:
        out = out.resize((size, size), Image.LANCZOS)
    out.save(f"{OUT}/{name}.png", optimize=True)

make("icon-512", 512)
make("icon-192", 192)
make("apple-touch-icon", 180)
make("maskable-512", 512, maskable=True)
print("done")
