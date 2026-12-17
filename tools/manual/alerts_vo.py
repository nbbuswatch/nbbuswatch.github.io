#!/usr/bin/env python3
"""Voice-over for tools/manual/alerts_intro_video.py: one wav per line (vo_0.wav ..).

  python3 tools/manual/alerts_vo.py <out_dir> [voice]     (default voice bf_emma)

Free, offline: pip install kokoro-onnx soundfile, plus the two model files from
github.com/thewh1teagle/kokoro-onnx releases (model-files-v1.0) in KOKORO_DIR (default /tmp/kok).
No Australian voice exists in Kokoro; bf_emma (British) was used. Keep LINES the same as VO in the video script.
"""
import os, sys
import soundfile as sf
from kokoro_onnx import Kokoro

LINES = [
    "Bus cancelled, and nobody told you? Bus Watch now has free cancellation alerts.",
    "Go to N B bus watch dot github dot I O, and tap the Alerts tab.",
    "Add the bus you catch. Pick the route, the direction, the time, and your days.",
    "Then tap, Turn on alerts, and allow notifications.",
    "If your bus gets cancelled, your phone tells you, straight away.",
    "And if it's put back on, you'll hear about that too.",
    "It's free. No app, no sign-up, and it uses hardly any data. On iPhone, add the site to your Home Screen first.",
]
out, voice = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "bf_emma")
kd = os.environ.get("KOKORO_DIR", "/tmp/kok")
k = Kokoro(os.path.join(kd, "kokoro-v1.0.onnx"), os.path.join(kd, "voices-v1.0.bin"))
os.makedirs(out, exist_ok=True)
for i, line in enumerate(LINES):
    a, sr = k.create(line, voice=voice, speed=1.0, lang="en-gb" if voice.startswith("b") else "en-us")
    sf.write(os.path.join(out, f"vo_{i}.wav"), a, sr)
    print(i, round(len(a) / sr, 2))
