"""Makes assets/reel_music.m4a: a short, original, upbeat backing track for the Instagram Reels.
Fully synthesised here, so there's no licensing issue. Run once by hand; the file is committed.
    python tools/make_music.py
"""
import os, subprocess, wave
import numpy as np

SR, BPM, BARS = 44100, 124, 8
BEAT = 60 / BPM
N = int(SR * BEAT * 4 * BARS)
t_all = np.arange(N) / SR
out = np.zeros(N)

def note(f):  # MIDI -> Hz
    return 440 * 2 ** ((f - 69) / 12)

def env(n, a=0.005, d=0.25):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)

def add(start_s, sig):
    i = int(start_s * SR)
    j = min(N, i + len(sig))
    out[i:j] += sig[: j - i]

def pluck(f, dur, vol, d=0.22):
    n = int(dur * SR); t = np.arange(n) / SR
    w = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)
    return vol * w * env(n, d=d)

# C - G - Am - F, twice (bright, feel-good)
chords = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]] * 2
for b, ch in enumerate(chords):
    bar = b * BEAT * 4
    # bass on 1 and 3, octave bounce on the offbeats
    for k, (off, oct_) in enumerate([(0, 0), (1, 12), (2, 0), (3, 12)]):
        add(bar + off * BEAT, pluck(note(ch[0] - 24 + oct_), BEAT, 0.32, d=0.18))
    # eighth-note arpeggio
    pat = [0, 1, 2, 1, 2, 1, 0, 2]
    for k, p in enumerate(pat):
        add(bar + k * BEAT / 2, pluck(note(ch[p] + 12), BEAT / 2, 0.16, d=0.14))
    # soft pad
    n = int(BEAT * 4 * SR); t = np.arange(n) / SR
    pad = sum(np.sin(2 * np.pi * note(m) * t) for m in ch) / 3
    add(bar, 0.07 * pad * np.minimum(1, t / 0.3) * np.minimum(1, (BEAT * 4 - t) / 0.3))
    # drums: kick on every beat, clap on 2 & 4, hats on offbeats
    for q in range(4):
        n = int(0.25 * SR); t = np.arange(n) / SR
        add(bar + q * BEAT, 0.55 * np.sin(2 * np.pi * (50 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 14))
        if q in (1, 3):
            n2 = int(0.18 * SR)
            add(bar + q * BEAT, 0.16 * np.random.default_rng(q + b).standard_normal(n2) * env(n2, d=0.05))
        n3 = int(0.05 * SR)
        add(bar + q * BEAT + BEAT / 2, 0.06 * np.random.default_rng(99 + q).standard_normal(n3) * env(n3, a=0.001, d=0.015))


# --- lead hook: whistly, bouncy, starts on beat one so it lands in the first second of a 10 s Reel ---
def lead(f, dur, vol):
    n = int(dur * SR); t = np.arange(n) / SR
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / 0.12)
    ph = 2 * np.pi * f * np.cumsum(vib) / SR
    w = np.sin(ph) + 0.30 * np.sin(2 * ph) + 0.18 * np.sign(np.sin(ph)) * 0.5 + 0.10 * np.sin(3 * ph)
    e = np.minimum(1, t / 0.008) * np.where(t < dur * 0.7, 1.0, np.exp(-(t - dur * 0.7) / 0.04)) * (0.85 + 0.15 * np.exp(-t / 0.08))
    return vol * w * e

def bell(f, dur, vol):
    n = int(dur * SR); t = np.arange(n) / SR
    return vol * (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 6)) * np.exp(-t * 4)

_ = None
E = 8  # eighth notes per bar
HOOK = [
    [76, _, 79, 76, _, 79, 81, 79],      # C   - "da, da-da, da-da-da"
    [74, _, _, 71, 74, _, 79, _],        # G
    [72, _, 76, 72, _, 76, 79, 81],      # Am
    [81, _, 79, _, 76, _, 74, _],        # F
    [76, _, 79, 76, _, 79, 81, 79],      # C   (hook again)
    [74, _, _, 71, 74, _, 79, _],        # G
    [72, _, 76, 79, _, 81, _, 84],       # Am  (climbs)
    [84, _, _, _, 79, _, _, _],          # F   (lands)
]
for b, bar_notes in enumerate(HOOK):
    bar = b * BEAT * 4
    for k, m in enumerate(bar_notes):
        if m is None:
            continue
        ln = 1                                   # hold until the next note (max 4 eighths)
        while k + ln < E and bar_notes[k + ln] is None and ln < 4:
            ln += 1
        dur = ln * BEAT / 2 * 0.92
        add(bar + k * BEAT / 2, lead(note(m), dur, 0.24))
        add(bar + k * BEAT / 2 + BEAT * 0.75, 0.35 * lead(note(m), dur * 0.6, 0.10))   # little echo
        if k % 4 == 0:
            add(bar + k * BEAT / 2, bell(note(m + 12), 0.6, 0.06))

out /= np.max(np.abs(out)) * 1.12
fade = int(1.5 * SR)
out[-fade:] *= np.linspace(1, 0, fade)
pcm = (np.stack([out, out], 1) * 32767).astype(np.int16)

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(os.path.join(root, "assets"), exist_ok=True)
wav = os.path.join(root, "assets", "_tmp.wav")
with wave.open(wav, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
dst = os.path.join(root, "assets", "reel_music.m4a")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-c:a", "aac", "-b:a", "160k", dst], check=True)
os.remove(wav)
print("made", dst)
