"""Makes assets/music/soft01..NN.m4a: easy, softish backing tracks for the Reels and stories. Original, written
from scratch and fully synthesised (no licensing issue). 13 Dec 2026: the owner asked for "easy softish tunes",
so these replaced the punchier funk and pop tracks in the random pick (those moved to assets/music_off/).
Each track: slow-ish tempo, warm pad chords, a gentle electric-piano/flute melody from a pentatonic scale,
soft bass and at most a quiet brushed beat, low-passed with a little echo. Run once by hand:
    python tools/make_soft_pack.py [count]"""
import os, subprocess, sys, wave
import numpy as np

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "music")
LEN = 26.0
PROGS = [[0, 9, 5, 7], [0, 5, 9, 7], [0, 4, 5, 5], [9, 5, 0, 7], [0, 7, 9, 5], [5, 0, 7, 9], [0, 2, 5, 7], [0, 5, 0, 7]]
KEYS = [60, 62, 65, 57, 63, 58, 64, 61]            # C, D, F, A, Eb, Bb, E, Db
BPMS = [84, 92, 78, 88, 96, 80, 90, 86]
PENTA = [0, 2, 4, 7, 9, 12, 14, 16]                 # major pentatonic over two octaves


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def chord_notes(root, deg):
    minor = deg in (9, 2, 4)
    r = root + deg
    return [r, r + (3 if minor else 4), r + 7, r + (10 if minor else 11)]   # soft 7th chords


def make(idx, seed):
    rng = np.random.default_rng(seed)
    key, bpm, prog = KEYS[idx % len(KEYS)], BPMS[idx % len(BPMS)], PROGS[idx % len(PROGS)]
    B = 60 / bpm
    N = int(SR * LEN)
    out = np.zeros(N + SR * 3)

    def add(t, sig):
        i = int(t * SR)
        j = min(len(out), i + len(sig))
        if j > i:
            out[i:j] += sig[:j - i]

    def pad(f, dur, v):
        n = int(dur * SR); t = np.arange(n) / SR
        w = sum(np.sin(2 * np.pi * f * d * t) for d in (0.997, 1.0, 1.003)) / 3
        e = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.6).clip(0)
        return v * w * e

    def keys_note(f, dur, v):   # soft electric piano
        n = int(dur * SR); t = np.arange(n) / SR
        w = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 3)
        e = np.minimum(1, t / 0.01) * np.exp(-t / 0.9) * np.where(t < dur * 0.9, 1, np.exp(-(t - dur * 0.9) / 0.1))
        return v * w * e

    def flute(f, dur, v):
        n = int(dur * SR); t = np.arange(n) / SR
        vib = 1 + 0.004 * np.sin(2 * np.pi * 5 * t) * np.minimum(1, t / 0.4)
        w = np.sin(2 * np.pi * f * np.cumsum(vib) / SR) + 0.08 * np.sin(4 * np.pi * f * t)
        e = np.minimum(1, t / 0.08) * np.where(t < dur * 0.85, 1, np.exp(-(t - dur * 0.85) / 0.1))
        return v * w * e

    def bass(f, dur, v):
        n = int(dur * SR); t = np.arange(n) / SR
        return v * np.sin(2 * np.pi * f * t) * np.minimum(1, t / 0.02) * np.exp(-t / 1.2)

    lead = flute if idx % 2 else keys_note
    beat = idx % 3 != 2           # every third track has no beat at all
    bar = 4 * B
    t0, k = 0.0, 0
    motif = [int(rng.integers(0, 6)) for _ in range(8)]   # one motif per track, repeated with small changes
    rhythm = [[1, 1, 1, 1], [1.5, .5, 1, 1], [2, 1, 1], [1, 1, 2], [.5, .5, 1, 2]]
    while t0 < LEN + bar:
        deg = prog[k % len(prog)]
        ch = chord_notes(key - 12, deg)
        for q in ch:
            add(t0, pad(hz(q), bar * 1.05, 0.05))
        add(t0, bass(hz(key - 24 + deg), bar * 0.95, 0.22))
        add(t0 + 2 * B, bass(hz(key - 24 + deg + 7), bar * 0.45, 0.12))
        if k % 4 != 3:   # melody rests every fourth bar, for space
            rh = rhythm[(k + idx) % len(rhythm)]
            t = t0
            for j, beats in enumerate(rh):
                step = motif[(j + k) % len(motif)] + (1 if k % 2 and j == len(rh) - 1 else 0)
                m = key + PENTA[min(step, len(PENTA) - 1)]
                add(t, lead(hz(m), beats * B * 0.95, 0.16))
                t += beats * B
        if beat:
            for b in range(4):
                tb = t0 + b * B
                if b in (0, 2):   # soft low kick
                    n = int(0.25 * SR); tt = np.arange(n) / SR
                    add(tb, 0.10 * np.sin(2 * np.pi * (45 + 40 * np.exp(-tt * 25)) * tt) * np.exp(-tt * 10))
                n3 = int(0.08 * SR); tt = np.arange(n3) / SR   # brushed shaker on the off-beat
                add(tb + B / 2, 0.012 * rng.standard_normal(n3) * np.minimum(1, tt / 0.01) * np.exp(-tt * 40))
        t0 += bar
        k += 1
    out = out[:N]
    out /= np.max(np.abs(out)) * 1.15
    fi, fo = int(0.8 * SR), int(2 * SR)
    out[:fi] *= np.linspace(0, 1, fi)
    out[-fo:] *= np.linspace(1, 0, fo)
    wav = f"/tmp/_soft{idx:02d}.wav"
    with wave.open(wav, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.stack([out, out], 1) * 32767).astype(np.int16).tobytes())
    dst = os.path.join(OUT, f"soft{idx + 1:02d}.m4a")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav,
                    "-af", "lowpass=f=2800,aecho=0.8:0.5:90|180:0.22|0.12,volume=2dB",
                    "-c:a", "aac", "-b:a", "160k", dst], check=True)
    os.remove(wav)
    return dst


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    os.makedirs(OUT, exist_ok=True)
    for i in range(count):
        print("made", make(i, 1300 + i))
