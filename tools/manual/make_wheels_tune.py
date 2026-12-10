"""Instrumental of the traditional public-domain melody ("Here We Go Round the Mulberry Bush", the tune "The Wheels
on the Bus" is sung to), fully synthesised, no lyrics. Made 11 Dec 2026 for the 24h time-lapse.
    python tools/manual/make_wheels_tune.py [seconds]   -> assets/music_special/wheels_bus.m4a"""
import os, subprocess, sys, wave
import numpy as np
SR, BPM = 44100, 132
B = 60 / BPM
LEN = float(sys.argv[1]) if len(sys.argv) > 1 else 32
N = int(SR * LEN)
out = np.zeros(N + SR)
def hz(m): return 440 * 2 ** ((m - 69) / 12)
def add(t, sig):
    i = int(t * SR); j = min(len(out), i + len(sig))
    if j > i: out[i:j] += sig[:j - i]
def env(n, a=0.006, d=0.3):
    t = np.arange(n) / SR; return np.minimum(1, t / a) * np.exp(-t / d)
def lead(f, dur, v=0.25):
    n = int(dur * SR); t = np.arange(n) / SR
    w = np.sin(2*np.pi*f*t) + 0.12*np.sin(4*np.pi*f*t)          # soft, flute-like (11 Dec: owner wanted softer tones)
    e = np.minimum(1, t/0.035) * np.exp(-t/1.2) * np.where(t < dur*0.85, 1, np.exp(-(t-dur*0.85)/0.08))
    return v * w * e
def bell(f, dur, v=0.035):
    n = int(dur * SR); t = np.arange(n) / SR
    return v * (np.sin(2*np.pi*f*t) + 0.4*np.sin(2*np.pi*f*2.76*t)*np.exp(-t*6)) * np.exp(-t*3)
def pluck(f, dur, v):
    n = int(dur * SR); t = np.arange(n) / SR
    return v * (np.sin(2*np.pi*f*t) + 0.1*np.sin(4*np.pi*f*t)) * env(n, a=0.02, d=0.25)
F4, G4, A4, C4, C5, E4 = 65, 67, 69, 60, 72, 64
# (note, beats); pickup note then 4 bars of 4/4 per line
MEL = [(C4, .5), (F4, 1), (F4, .5), (F4, .5), (F4, 1), (A4, 1), (C5, 1), (A4, 1), (F4, 2),
       (G4, 1), (E4, 1), (C4, 2), (C5, 1), (A4, 1), (F4, 1.5),
       (C4, .5), (F4, 1), (F4, .5), (F4, .5), (F4, 1), (A4, 1), (C5, 1), (A4, 1), (F4, 1),
       (G4, 1.5), (C4, .5), (C4, 1), (F4, 3.5)]
loop_beats = sum(b for _, b in MEL)
CH = {0: [53, 57, 60], 1: [48, 52, 55]}   # F and C chords
t0 = 0.0
while t0 < LEN:
    t = t0
    for m, bt in MEL:
        add(t, lead(hz(m + 12), bt * B * 0.95))
        if bt >= 1: add(t, bell(hz(m + 24), 0.5))
        t += bt * B
    # oom-pah bass + chords following the tune (F, F, C, F pattern per line)
    prog = [0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0]
    for k in range(int(loop_beats // 2)):
        ch = CH[prog[k % len(prog)]]
        tb = t0 + B * 0.5 + k * 2 * B
        add(tb, pluck(hz(ch[0] - 12), B, 0.30))
        for q in ch: add(tb + B, pluck(hz(q), B * 0.8, 0.07))
    # light drums: kick on beats, shaker on offbeats
    for k in range(int(loop_beats)):
        tb = t0 + B * 0.5 + k * B
        n = int(0.2 * SR); tt = np.arange(n) / SR
        if k % 2 == 0: add(tb, 0.15 * np.sin(2*np.pi*(50 + 80*np.exp(-tt*30))*tt) * np.exp(-tt*14))
        n3 = int(0.05 * SR); add(tb + B / 2, 0.015 * np.random.default_rng(k).standard_normal(n3) * env(n3, 0.001, 0.015))
    t0 += loop_beats * B
out = out[:N]
out /= np.max(np.abs(out)) * 1.12
f = int(1.5 * SR); out[-f:] *= np.linspace(1, 0, f)
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
wav = "/tmp/_wheels.wav"
with wave.open(wav, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.stack([out, out], 1) * 32767).astype(np.int16).tobytes())
dst = os.path.join(root, "assets", "music_special", "wheels_bus.m4a")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", "lowpass=f=3200,aecho=0.8:0.6:60|120:0.25|0.15,volume=-3dB",
                "-c:a", "aac", "-b:a", "160k", dst], check=True)
print("made", dst)
