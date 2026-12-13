#!/usr/bin/env python3
"""Narration with ElevenLabs (your own API key): text -> narration.wav + words.json (word timings).

  python3 tools/voice.py tts --script narration.txt --out runs/<id>/  [--voice WTUK291rZZ9CLPCiFTfh] [--dry-run]
  python3 tools/voice.py stt --audio runs/<id>/narration.wav --out runs/<id>/transcript.json [--dry-run]

Default voice: "Mark - Normal", a public ElevenLabs library voice (calm narrator). Never clone a real person's voice.
"""
from __future__ import annotations
import argparse
import base64
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_config, need  # noqa: E402

API = "https://api.elevenlabs.io/v1"
SETTINGS = {"stability": 0.45, "similarity_boost": 0.8, "style": 0.15, "use_speaker_boost": True}


def chars_to_words(al: dict) -> list:
    words, cur, st, en = [], "", None, None
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur:
                words.append([cur, round(st, 3), round(en, 3)]); cur = ""
            continue
        if not cur:
            st = s
        cur += ch; en = e
    if cur:
        words.append([cur, round(st, 3), round(en, 3)])
    return words


def tts(a, cfg):
    text = Path(a.script).read_text(encoding="utf-8").strip()
    body = {"text": text, "model_id": a.model, "voice_settings": SETTINGS}
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.dry_run:
        print(json.dumps({"POST": f"{API}/text-to-speech/{a.voice}/with-timestamps", "body": body}, indent=1)[:2000]); return 0
    import requests
    key = need(cfg, "ELEVENLABS_API_KEY", "Get one at elevenlabs.io (Profile -> API keys).")
    r = requests.post(f"{API}/text-to-speech/{a.voice}/with-timestamps?output_format=mp3_44100_192",
                      headers={"xi-api-key": key}, json=body, timeout=300)
    if r.status_code != 200:
        raise SystemExit(f"ElevenLabs error {r.status_code}: {r.text[:300]}")
    j = r.json()
    (out / "narration.mp3").write_bytes(base64.b64decode(j["audio_base64"]))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out / "narration.mp3"), "-ar", "44100", "-ac", "2",
                    str(out / "narration.wav")], check=True)
    words = chars_to_words(j.get("normalized_alignment") or j["alignment"])
    (out / "words.json").write_text(json.dumps(words))
    dur = words[-1][2] if words else 0
    print(f"narration: {len(words)} words, {dur:.2f}s, {len(words)/max(dur,0.01):.2f} words/s -> {out}/narration.wav, words.json")
    return 0


def stt(a, cfg):
    if a.dry_run:
        print(json.dumps({"POST": f"{API}/speech-to-text", "model_id": "scribe_v1", "file": a.audio})); return 0
    import requests
    key = need(cfg, "ELEVENLABS_API_KEY", "Get one at elevenlabs.io (Profile -> API keys).")
    with open(a.audio, "rb") as f:
        r = requests.post(f"{API}/speech-to-text", headers={"xi-api-key": key}, data={"model_id": "scribe_v1"},
                          files={"file": (Path(a.audio).name, f)}, timeout=600)
    if r.status_code != 200:
        raise SystemExit(f"ElevenLabs error {r.status_code}: {r.text[:300]}")
    Path(a.out).write_text(json.dumps(r.json(), indent=1))
    print("transcript saved:", a.out)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["tts", "stt"])
    ap.add_argument("--script"); ap.add_argument("--audio"); ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="WTUK291rZZ9CLPCiFTfh"); ap.add_argument("--model", default="eleven_multilingual_v2")
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--config")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    return tts(a, cfg) if a.cmd == "tts" else stt(a, cfg)


if __name__ == "__main__":
    sys.exit(main())
