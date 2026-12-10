"""Makes assets/music/track01..NN.m4a: a pack of short, original, fully synthesised backing tracks for the
Reels (no licensing issue). Each track gets its own key, tempo, chords, groove and hook, so the Reels don't
all sound the same; one is picked at random per Reel (card_styles._music_input). Run once by hand:
    python tools/make_music_pack.py [count]
Added 11 Dec 2026 (owner asked for random music back on the daily Reels)."""
import os, subprocess, sys, wave
import numpy as np

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "music")
PROGS = [[0, 7, 9, 5], [0, 5, 7, 5], [9, 5, 0, 7], [0, 9, 5, 7], [2, 7, 0, 0], [0, 4, 5, 7]]   # I V vi IV etc.
QUAL = {0: "M", 2: "m", 4: "m", 5: "M", 7: "M", 9: "m"}


def note(m):
    return 440 * 2 ** ((m - 69) / 12)


def track(seed):
    rng = np.random.default_rng(seed)
    bpm = int(rng.integers(100, 134))
    beat = 60 / bpm
    bars = 8
    n_all = int(SR * beat * 4 * bars) + SR
    out = np.zeros(n_all)
    key = 57 + int(rng.integers(0, 8))           # A3..E4 root
    prog = PROGS[int(rng.integers(len(PROGS)))] * 2
    groove = int(rng.integers(3))                # 0 four-on-floor, 1 half-time, 2 skip/shuffle
    swing = 0.06 if groove == 2 else 0.0
    bright = rng.uniform(0.15, 0.45)             # harmonics on the plucks
    lead_kind = int(rng.integers(3))             # whistle, square-ish, bell

    def add(t0, sig):
        i = int(t0 * SR); j = min(n_all, i + len(sig))
        if j > i:
            out[i:j] += sig[: j - i]

    def env(n, a=0.005, d=0.25):
        t = np.arange(n) / SR
        return np.minimum(1, t / a) * np.exp(-t / d)

    def pluck(f, dur, vol, d=0.2):
        n = int(dur * SR); t = np.arange(n) / SR
        w = np.sin(2 * np.pi * f * t) + bright * np.sin(4 * np.pi * f * t) + bright / 3 * np.sin(6 * np.pi * f * t)
        return vol * w * env(n, d=d)

    def lead(f, dur, vol):
        n = int(dur * SR); t = np.arange(n) / SR
        vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / 0.12)
        ph = 2 * np.pi * f * np.cumsum(vib) / SR
        if lead_kind == 0:
            w = np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.1 * np.sin(3 * ph)
        elif lead_kind == 1:
            w = 0.6 * np.tanh(3 * np.sin(ph)) + 0.3 * np.sin(2 * ph)
        else:
            w = (np.sin(ph) + 0.5 * np.sin(2.76 * ph) * np.exp(-t * 5)) * np.exp(-t * 2.5)
        e = np.minimum(1, t / 0.008) * np.where(t < dur * 0.7, 1.0, np.exp(-(t - dur * 0.7) / 0.04))
        return vol * w * e

    def chord(deg):
        r = key + deg
        return [r, r + (4 if QUAL[deg] == "M" else 3), r + 7]

    arp = [[0, 1, 2, 1, 2, 1, 0, 2], [0, 2, 1, 2, 0, 2, 1, 2], [2, 1, 0, 1, 2, 1, 0, 1]][int(rng.integers(3))]
    for b, deg in enumerate(prog):
        bar = b * beat * 4
        ch = chord(deg)
        for k, (off, o) in enumerate([(0, 0), (1, 12), (2, 0), (3, 12)] if groove != 1 else [(0, 0), (2.5, 0)]):
            add(bar + off * beat, pluck(note(ch[0] - 24 + o), beat, 0.30, d=0.18))
        for k, p in enumerate(arp):
            add(bar + k * beat / 2 + (swing * beat if k % 2 else 0), pluck(note(ch[p] + 12), beat / 2, 0.14, d=0.13))
        n = int(beat * 4 * SR); t = np.arange(n) / SR
        pad = sum(np.sin(2 * np.pi * note(m) * t) for m in ch) / 3
        add(bar, 0.06 * pad * np.minimum(1, t / 0.3) * np.minimum(1, (beat * 4 - t) / 0.3))
        kicks = [0, 1, 2, 3] if groove == 0 else [0, 2.5] if groove == 1 else [0, 1.5, 2, 3.5]
        for q in kicks:
            n = int(0.25 * SR); t = np.arange(n) / SR
            add(bar + q * beat, 0.5 * np.sin(2 * np.pi * (50 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 14))
        for q in ((1, 3) if groove != 1 else (2,)):
            n2 = int(0.18 * SR)
            add(bar + q * beat, 0.15 * rng.standard_normal(n2) * env(n2, d=0.05))
        for q in range(8 if groove != 1 else 4):
            step = beat / 2 if groove != 1 else beat
            n3 = int(0.05 * SR)
            add(bar + q * step + (swing * beat if q % 2 else 0), 0.05 * rng.standard_normal(n3) * env(n3, a=0.001, d=0.015))
    # hook: a 2-bar phrase from chord tones, repeated with a lift on the last pass
    phrase = []
    for b in range(2):
        ch = chord(prog[b])
        pool = [m + 12 for m in ch] + [ch[0] + 24]
        bar_n = []
        for k in range(8):
            bar_n.append(None if rng.random() < 0.35 and k else int(rng.choice(pool)))
        phrase.append(bar_n)
    for b in range(bars):
        notes = phrase[b % 2]
        lift = 12 if b >= 6 and rng.random() < 0.5 else 0
        ch = chord(prog[b])
        for k, m in enumerate(notes):
            if m is None:
                continue
            # keep the hook on the current chord: snap to the nearest chord tone
            cands = [c + 12 * o for c in ch for o in (1, 2, 3)]
            m = min(cands, key=lambda c: abs(c - m)) + lift
            ln = 1
            while k + ln < 8 and notes[k + ln] is None and ln < 4:
                ln += 1
            add(b * beat * 4 + k * beat / 2, lead(note(m), ln * beat / 2 * 0.9, 0.2))
    out = out[: int(SR * beat * 4 * bars)]
    out /= np.max(np.abs(out)) * 1.12
    fade = int(1.2 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out, bpm


def main(count=8):
    os.makedirs(OUT, exist_ok=True)
    for i in range(1, count + 1):
        a, bpm = track(1000 + i * 7)
        pcm = (np.stack([a, a], 1) * 32767).astype(np.int16)
        wav = os.path.join(OUT, "_tmp.wav")
        with wave.open(wav, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
        dst = os.path.join(OUT, f"track{i:02d}.m4a")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-c:a", "aac", "-b:a", "128k", dst], check=True)
        os.remove(wav)
        print("made", dst, f"{bpm} bpm, {len(a) / SR:.1f}s")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8)
