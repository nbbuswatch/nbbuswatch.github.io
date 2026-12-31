"""Voice-over for the daily Reel (27 Dec 2026, owner: "Replace the audio with an australian soft voice
from the eleven labs plugin").

Uses the ElevenLabs text-to-speech API with the GitHub secret ELEVENLABS_API_KEY. Voice: the secret
ELEVENLABS_VOICE_ID if set, otherwise "Charlie" (an Australian voice in ElevenLabs' default set), read slowly
and calmly. No key, or any error: returns None and the Reel keeps its soft music, so a post never fails
because of the voice. ElevenLabs' free plan asks for a credit, so posts with the voice say so in the caption.
"""
import os

import requests

DEFAULT_VOICE = "IKne3meq5aSn9XLyUdCD"   # Charlie, Australian (ElevenLabs default voices)
MODEL = "eleven_multilingual_v2"
CREDIT = "🎙️ Voice: ElevenLabs"


def say(text, out_mp3):
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key or not text:
        return None
    voice = os.environ.get("ELEVENLABS_VOICE_ID", "").strip() or DEFAULT_VOICE
    try:
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
                          params={"output_format": "mp3_44100_128"},
                          headers={"xi-api-key": key, "Accept": "audio/mpeg"},
                          json={"text": text, "model_id": MODEL,
                                "voice_settings": {"stability": 0.7, "similarity_boost": 0.75, "style": 0.0,
                                                   "use_speaker_boost": True, "speed": 0.95}},
                          timeout=60)
        if r.status_code >= 400 or not r.content or not r.headers.get("content-type", "").startswith("audio"):
            print("Voice not made:", r.status_code, r.text[:160] if r.status_code >= 400 else "no audio")
            return None
        with open(out_mp3, "wb") as fh:
            fh.write(r.content)
        return out_mp3
    except requests.RequestException as exc:
        print("Voice not made:", type(exc).__name__)
        return None
