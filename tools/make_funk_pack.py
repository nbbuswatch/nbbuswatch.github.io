"""Original funk / groove backing tracks for the Reels and videos (11 Dec 2026, owner liked the funk samples).
All written here from scratch (no existing songs). Each track is different: key, tempo, swing, drum pattern,
bass line, chords, lead sound and extra percussion. 24 s each, no fade (the video fades it out).
    python tools/make_funk_pack.py   -> assets/music/funk04.m4a ... funk13.m4a
    (funk01-03 = the first 3 samples he liked: python tools/manual/make_funk_first3.py)"""
import os, subprocess, tempfile, wave
import numpy as np
SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "music")
def hz(m): return 440 * 2 ** ((m - 69) / 12)

def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t * d)

class Kit:
    def __init__(self, rng): self.r = rng
    def kick(self, v=.55, tone=45):
        n = int(.25 * SR); t = np.arange(n) / SR
        return v * np.sin(2 * np.pi * (tone + 90 * np.exp(-t * 35)) * t) * np.exp(-t * 12)
    def snare(self, v=.28, tone=190):
        n = int(.2 * SR); t = np.arange(n) / SR
        return v * (.7 * self.r.standard_normal(n) * np.exp(-t * 22) + .4 * np.sin(2 * np.pi * tone * t) * np.exp(-t * 25))
    def clap(self, v=.22):
        n = int(.18 * SR); t = np.arange(n) / SR; x = self.r.standard_normal(n)
        e = sum(np.exp(-np.maximum(0, t - k * .011) * 60) * (t >= k * .011) for k in range(3)) + .5 * np.exp(-t * 18)
        return v * x * e * .5
    def hat(self, v=.06, open_=False):
        n = int((.18 if open_ else .05) * SR); t = np.arange(n) / SR
        x = np.diff(np.concatenate([[0], self.r.standard_normal(n)]))
        return v * x * np.exp(-t * (12 if open_ else 70))
    def cowbell(self, v=.05):
        n = int(.15 * SR); t = np.arange(n) / SR
        return v * (np.sign(np.sin(2 * np.pi * 540 * t)) + np.sign(np.sin(2 * np.pi * 800 * t))) * np.exp(-t * 25)
    def conga(self, v=.15, f=220):
        n = int(.2 * SR); t = np.arange(n) / SR
        return v * np.sin(2 * np.pi * f * (1 + .3 * np.exp(-t * 40)) * t) * np.exp(-t * 16)
    def tamb(self, v=.04):
        n = int(.09 * SR); t = np.arange(n) / SR
        return v * np.diff(np.concatenate([[0], self.r.standard_normal(n)])) * np.exp(-t * 30) * (1 + .5 * np.sin(2 * np.pi * 30 * t))

def bass(m, d, v, kind):
    n = int(d * SR); t = np.arange(n) / SR; f = hz(m)
    if kind == "slap":
        w = np.sin(2*np.pi*f*t) + .6*np.sin(4*np.pi*f*t)*np.exp(-t*20) + .3*np.sin(6*np.pi*f*t)*np.exp(-t*30)
    elif kind == "synth":   # moog-ish saw, filtered by a decaying harmonic count
        w = sum(np.sin(2*np.pi*f*k*t) / k * np.exp(-t*k*3) for k in range(1, 7))
    else:   # round finger bass
        w = np.sin(2*np.pi*f*t) + .25*np.sin(4*np.pi*f*t)
    return v * w * np.minimum(1, t / .004) * np.exp(-t * 3) * np.where(t < d * .85, 1, .2)

def chord(ms, d, v, kind):
    n = int(d * SR); t = np.arange(n) / SR; o = np.zeros(n)
    for m in ms:
        f = hz(m)
        if kind == "clav": o += .5*np.sign(np.sin(2*np.pi*f*t)) + np.sin(2*np.pi*f*t)
        elif kind == "organ": o += np.sin(2*np.pi*f*t) + .5*np.sin(4*np.pi*f*t) + .3*np.sin(6*np.pi*f*t) + .2*np.sin(np.pi*f*t)
        elif kind == "guitar": o += sum(np.sin(2*np.pi*f*k*t) * (.7**k) for k in range(1, 6))
        else: o += np.sin(2*np.pi*f*t) + .3*np.sin(4*np.pi*f*t)*np.exp(-t*4)   # rhodes
    dec = {"clav": 14, "guitar": 18, "organ": 6, "rhodes": 3}[kind]
    return v * o * np.minimum(1, t / .003) * np.exp(-t * dec)

def lead(m, d, v, kind):
    n = int(d * SR); t = np.arange(n) / SR
    f = hz(m) * (1 + .005 * np.sin(2*np.pi*5.5*t) * np.minimum(1, t/.15))
    ph = 2 * np.cumsum(np.pi * f) / SR
    if kind == "horn": w = np.sin(ph) + .45*np.sin(2*ph) + .3*np.sin(3*ph) + .15*np.sin(4*ph)
    elif kind == "flute": w = np.sin(ph) + .1*np.sin(2*ph)
    elif kind == "synth": w = sum(np.sin(k*ph) / k for k in range(1, 8))
    elif kind == "whistle": w = np.sin(ph)
    else: w = np.sin(ph) + .3*np.sin(3*ph) + .1*np.sin(5*ph)   # reed / sax-ish
    a = .03 if kind in ("horn", "reed") else .01
    return v * w * np.minimum(1, t/a) * np.where(t < d*.85, 1, np.exp(-(t-d*.85)/.03))

MINOR_PENT, DORIAN, MIXO = [0, 3, 5, 7, 10], [0, 2, 3, 5, 7, 9, 10], [0, 2, 4, 5, 7, 9, 10]
KICKS = [[0, 6, 10], [0, 3, 8, 10], [0, 7, 10, 13], [0, 4, 8, 12], [0, 6, 9, 14], [0, 10, 11]]
BASS_RHYTHMS = [[0, 3, 6, 8, 10, 13, 14], [0, 2, 4, 6, 8, 10, 12, 14], [0, 3, 7, 10, 12], [0, 1, 4, 6, 9, 11, 14],
                [0, 6, 7, 10, 12, 15], [0, 3, 4, 8, 11, 14]]
CHORD_RHYTHMS = [[2, 5, 7, 10, 13], [4, 12], [2, 6, 10, 14], [3, 6, 11, 14], [0, 7, 12], [2, 3, 10, 11]]
PROGS = [[0, 0, 5, 0], [0, 5], [0, 0, 3, 5], [0, -2, -4, -2], [0, 5, 7, 5], [0, 0, 0, 7], [0, 3]]

def track(i, key, bpm, swing, mode, bass_kind, chord_kind, lead_kind, extras, secs=24.0):
    rng = np.random.default_rng(1000 + i)
    K = Kit(rng)
    B = 60 / bpm; s = B / 4; N = int(secs * SR); o = np.zeros(N + SR)
    def add(t, x):
        a = int(t * SR); b = min(len(o), a + len(x))
        if b > a: o[a:b] += x[:b - a]
    def sw(k): return swing * s if k % 2 else 0
    scale = mode
    kick = KICKS[i % len(KICKS)]
    brh = BASS_RHYTHMS[(i * 5) % len(BASS_RHYTHMS)]
    crh = CHORD_RHYTHMS[(i * 3) % len(CHORD_RHYTHMS)]
    prog = PROGS[(i * 2) % len(PROGS)]
    # bass line: 2 bars, root heavy with scale moves and octave pops (fixed per track so it grooves)
    def bass_bar():
        notes = []
        for j, k in enumerate(brh):
            if j == 0: deg = 0
            else: deg = rng.choice([0, 0, 12, scale[rng.integers(1, len(scale))], -2 if 10 in scale else -1, 7])
            nxt = brh[j + 1] if j + 1 < len(brh) else 16
            notes.append((k, int(deg), max(1, min(nxt - k, 3))))
        return notes
    bass_bars = [bass_bar(), bass_bar()]
    # melody: 4 bars, motif + answer, from minor pentatonic (or the mode) up high
    pool = sorted({p + 12 * o_ for p in (MINOR_PENT if lead_kind != "whistle" else scale) for o_ in (0, 1)})
    def phrase():
        out, k = [], int(rng.choice([0, 0, 2]))
        while k < 16:
            l = int(rng.choice([1, 2, 2, 3, 4]))
            if rng.random() < .22: k += l; continue
            out.append((k, int(rng.choice(pool[2:10])), l)); k += l
        return out
    motif, answer, ending = phrase(), phrase(), phrase()
    mel = [motif, answer, motif, ending]
    bar = 0
    while bar * 16 * s < secs + 1:
        T = bar * 16 * s
        root = key + prog[bar % len(prog)]
        for k in range(16):
            tk = T + k * s + sw(k)
            if k in kick or (bar % 2 and k == 14 and 14 not in kick): add(tk, K.kick())
            if k in (4, 12): add(tk, K.clap() if "clap" in extras else K.snare())
            if k in (7, 15) and bar % 2 and "ghost" in extras: add(tk, K.snare(.07))
            if "16hat" in extras or k % 2 == 0: add(tk, K.hat(.07 if k % 4 == 2 else .035, open_=(k == 14 and "openhat" in extras)))
            if "cowbell" in extras and k in (0, 4, 8, 12): add(tk, K.cowbell())
            if "conga" in extras and k in (3, 6, 7, 11, 14): add(tk, K.conga(f=220 if k % 2 else 300))
            if "tamb" in extras and k % 4 == 2: add(tk, K.tamb())
        for k, deg, l in bass_bars[bar % 2]:
            add(T + k * s + sw(k), bass(root - 24 + deg, l * s, .36, bass_kind))
        third = 3 if scale is not MIXO else 4
        ch = [root, root + third, root + 7, root + 10]
        if chord_kind in ("organ",):
            add(T, chord(ch, 8 * s, .03, chord_kind)); add(T + 8 * s, chord(ch, 8 * s, .03, chord_kind))
        for k in crh:
            add(T + k * s + sw(k), chord([c + (12 if chord_kind == "guitar" else 0) for c in ch], s * .9, .055, chord_kind))
        if chord_kind == "rhodes": add(T, chord([c - 12 for c in ch], 16 * s, .03, "rhodes"))
        if bar >= 2:   # 2 bars of groove, then the tune comes in
            for k, deg, l in mel[(bar - 2) % 4]:
                add(T + k * s + sw(k), lead(key + 12 + deg, l * s, .11, lead_kind))
        bar += 1
    o = o[:N]; o /= np.abs(o).max() * 1.1
    wav = os.path.join(tempfile.gettempdir(), f"_funk{i}.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.stack([o, o], 1) * 32767).astype(np.int16).tobytes())
    dst = os.path.join(OUT, f"funk{i:02d}.m4a")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af",
                    "aecho=0.8:0.4:40:0.12,loudnorm=I=-14:TP=-1.5", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", dst], check=True)
    print("made", dst, bpm, "bpm")

# (key midi, bpm, swing, scale, bass, chords, lead, extras) - every track different
TRACKS = [
    (52, 104, .12, DORIAN, "slap", "clav", "horn", {"ghost", "openhat"}),          # 1 classic 70s funk
    (57, 118, .0, MINOR_PENT, "synth", "guitar", "synth", {"16hat", "clap", "openhat"}),  # 2 disco-funk
    (50, 92, .25, DORIAN, "slap", "rhodes", "reed", {"ghost"}),                    # 3 slow sleazy groove
    (55, 110, .08, MIXO, "finger", "organ", "horn", {"cowbell", "ghost"}),         # 4 organ party funk
    (53, 96, .18, DORIAN, "finger", "rhodes", "flute", {"conga", "tamb"}),         # 5 latin-soul
    (48, 122, .0, MINOR_PENT, "synth", "clav", "synth", {"16hat", "clap"}),        # 6 boogie electro-funk
    (56, 100, .15, MIXO, "slap", "guitar", "whistle", {"tamb", "openhat"}),        # 7 cop-chase strut
    (51, 88, .3, DORIAN, "finger", "organ", "reed", {"ghost", "conga"}),           # 8 lazy hip-hop swing
    (58, 114, .05, MINOR_PENT, "slap", "clav", "horn", {"cowbell", "16hat"}),      # 9 brassy stomp
    (54, 106, .2, MIXO, "synth", "rhodes", "flute", {"openhat", "tamb"}),          # 10 sunny beach funk
    (49, 98, .1, DORIAN, "finger", "guitar", "synth", {"clap", "ghost"}),          # 11 night-drive groove
    (60, 126, .0, MIXO, "slap", "organ", "whistle", {"16hat", "cowbell", "clap"}),  # 12 fast and cheeky
    (47, 94, .22, MINOR_PENT, "synth", "clav", "reed", {"conga", "openhat"}),      # 13 deep bassy swagger
]
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for i, t in enumerate(TRACKS, 1):
        if i > 3:   # funk01-03 are the 3 samples the owner picked (tools/manual/make_funk_first3.py)
            track(i, *t)
